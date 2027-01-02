"""Russian names typed in Latin letters ("aptechka") back into Russian ("Аптечка").
The exact words are taken from inside the file where they are found there; otherwise every spelling the
letters can stand for is tried and the most common Russian word wins. Real English titles are left alone. The result is always a suggestion."""
import heapq
import math
import re
from bisect import bisect_left
from functools import lru_cache

from . import names

CYRILLIC = re.compile(r"[а-яё]", re.I)
LATIN_WORD = re.compile(r"[a-z']+", re.I)

# one spelling for comparing, whatever way of writing Russian in Latin letters was used
_PLAIN = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
                  ["a", "b", "v", "g", "d", "e", "e", "zh", "z", "i", "i", "k", "l", "m", "n", "o", "p", "r",
                   "s", "t", "u", "f", "h", "c", "ch", "sh", "sh", "", "i", "", "e", "iu", "ia"]))
_SAME = (("shch", "sh"), ("sch", "sh"), ("zh", "ž"), ("kh", "h"), ("x", "h"), ("tz", "c"), ("ts", "c"),
         ("yo", "e"), ("jo", "e"), ("y", "i"), ("j", "i"), ("w", "v"))

# marks of English: such a title stays as it is
_ENGLISH_LETTERS = re.compile(r"th|wh|ph|gh|ck|oo|ee|ou|qu|w|q|tion|sion|c[lrtsk]|^y[^aeou']")
_ENGLISH_WORDS = set("""
a an the and or of for with your my our how to in on at is are be it its this that guide book books
health healthy back spine neck pain sleep course lesson part intro full free training trainer workout
body mind food stress programme method manual notes report final new file document draft master class
home life day week month list base basic basics face facial knee hip foot feet hand hands posture anatomy
physiology therapy massage fitness stretch stretching core muscle muscles nutrition recipe recipes child
children chair coach coaching choice change chapter art exercise exercises practice beginner beginners
english women woman men man care self love work time brain heart skin hair eye eyes menu resume invoice
cat home design pro plus mini max image backup setup install jira sapiens grit linux mint spark python windows
""".split())
# marks of Russian, for a title where some word is not in the dictionary (a surname)
_RUSSIAN = re.compile(r"zh|kh|shch|ya|yu|ja|ju|iy|yy|ij|ch|sh|'|(?:ka|ki|ku|ie|iya|ii|ost|ova|eva|aya|oe|ye|oy|ov|ina|enko|skiy)$")
_SHORT_WORDS = {"i", "v", "s", "k", "u", "o"}

# What a piece of Latin spelling can stand for, the usual reading first. The number is how unusual it is.
_PIECES = {
    "shch": "щ:0 сч:1", "sch": "щ:0 сч:.5", "tsya": "тся:0 ця:1", "tsk": "тск:0 цк:1", "zh": "ж:0", "kh": "х:0",
    "ts": "ц:0 тс:.5", "tz": "ц:0", "ch": "ч:0", "sh": "ш:0", "yo": "ё:0 йо:.5 ьо:.7", "jo": "ё:0 йо:.5",
    "yu": "ю:0 ью:.5", "ju": "ю:0 ью:.5", "ya": "я:0 ья:.5 ъя:.9", "ja": "я:0 ья:.5 ъя:.9",
    "ye": "е:0 ье:.5 ые:.5 ъе:.7", "iy": "ий:0 ый:.7", "yy": "ый:0 ий:.7", "yi": "ый:0 ьи:.5", "ij": "ий:0",
    "a": "а:0", "b": "б:0", "c": "ц:0", "d": "д:0", "e": "е:0 э:.5 ё:.6 ъе:.7", "f": "ф:0", "g": "г:0", "h": "х:0",
    "i": "и:0 ы:.8 й:.8 ий:.8 ьи:.8", "j": "й:0 ж:.5", "k": "к:0", "l": "л:0", "m": "м:0", "n": "н:0",
    "o": "о:0 ё:.8", "p": "п:0", "q": "к:0", "r": "р:0", "s": "с:0", "t": "т:0", "u": "у:0 ю:.8", "v": "в:0",
    "w": "в:0", "x": "кс:0 х:.3", "y": "ы:0 й:0 ий:.5 ый:.5 ь:.8", "z": "з:0", "'": "ь:0",
}
_PIECES = {latin: [(r, float(c)) for r, c in (o.split(":") for o in options.split())]
           for latin, options in _PIECES.items()}
SOFT = .6           # a soft sign that was left out in Latin: "dyshat" -> дышать
_SOFT_AFTER = set("бвдзлмнпрстфш" "чщж")
_VOWELS = set("аеёиоуыэюя")
_WEIGHT = 1.5       # how much an unusual reading of the letters counts against how common a word is
_REAL = 2.0         # zipf frequency from which a spelling counts as a Russian word
_words = None


def vocabulary():
    """(word -> how common it is, the words sorted), from the free wordfreq list, loaded when first needed."""
    global _words
    if _words is None:
        import wordfreq
        frequencies = wordfreq.get_frequency_dict("ru", "large")
        _words = (frequencies, sorted(frequencies))
    return _words


def _zipf(word: str) -> float:
    frequency = vocabulary()[0].get(word, 0)
    return math.log10(frequency) + 9 if frequency else 0.0


def _begins(text: str) -> bool:
    """Is there a Russian word that starts like this?"""
    words = vocabulary()[1]
    at = bisect_left(words, text)
    return at < len(words) and words[at].startswith(text)


@lru_cache(maxsize=4096)
def russian_word(latin: str):
    """(Russian spelling, is it a Russian word) for one word written in Latin letters.
    Every spelling the letters can stand for is tried; the most common real word wins."""
    latin = latin.lower()
    best, steps = (0.0, ""), 0
    queue = [(0.0, 0, "")]
    while queue and steps < 20000:
        cost, at, built = heapq.heappop(queue)
        steps += 1
        if at == len(latin):
            endings = [(built, cost)]
            if built[-1:] in _SOFT_AFTER:
                endings.append((built + "ь", cost + SOFT))
            for word, price in endings:
                common = _zipf(word)
                if common >= _REAL and common - _WEIGHT * price > best[0]:
                    best = (common - _WEIGHT * price, word)
            continue
        for size in (4, 3, 2, 1):
            options = _PIECES.get(latin[at:at + size]) if at + size <= len(latin) else None
            if options is None:
                continue
            for russian, extra in options:
                if latin[at:at + size] == "y" and russian in ("й", "ы"):  # "chay" -> чай, "dyhanie" -> дыхание
                    extra = 0.0 if (russian == "й") == (built[-1:] in _VOWELS) else .5
                grown = built + russian
                if _begins(grown):
                    heapq.heappush(queue, (cost + extra, at + size, grown))
                if built[-1:] in _SOFT_AFTER and _begins(built + "ь" + russian):
                    heapq.heappush(queue, (cost + extra + SOFT, at + size, built + "ь" + russian))
    if best[1]:
        return best[1], True
    plain, at = "", 0
    while at < len(latin):  # not a known word (a surname, a brand): letter by letter
        size = next((n for n in (4, 3, 2, 1) if latin[at:at + n] in _PIECES), 1)
        piece = latin[at:at + size]
        if piece == "y":
            plain += "й" if plain[-1:] in _VOWELS else "ы"
        else:
            plain += _PIECES[piece][0][0] if piece in _PIECES else piece
        at += size
    return plain, False


def canon(text: str) -> str:
    latin = "".join(_PLAIN.get(c, c) for c in text.lower() if c.isalnum())
    for variant, same in _SAME:
        latin = latin.replace(variant, same)
    return re.sub(r"(.)\1+", r"\1", latin)


def is_latin(title: str) -> bool:
    return bool(LATIN_WORD.search(title)) and not CYRILLIC.search(title)


def _spaced(title: str) -> str:
    """"dyhanie-i-son" and "dyhanie_i_son" as words with spaces."""
    text = title.replace("_", " ")
    if " " not in text.strip():
        text = text.replace("-", " ").replace("+", " ")
    return " ".join(text.split())


def to_russian(title: str) -> str:
    after_name = [False]

    def convert(match):
        word = match.group(0)
        russian = russian_word(word)[0]
        first = len(word) > 1 and _is_first_name(word)
        capital = word[0].isupper() or first or after_name[0]  # "anna bonina" is a person
        after_name[0] = first
        return russian[:1].upper() + russian[1:] if capital else russian

    text = LATIN_WORD.sub(convert, _spaced(title))
    text = re.sub(r"((?:^|\. | - )\W*)([а-яё])", lambda m: m.group(1) + m.group(2).upper(), text)
    return text


def _is_first_name(word: str) -> bool:
    return canon(word) in {canon(name) for name in names.FIRST_NAMES if CYRILLIC.match(name)}


def is_translit(title: str) -> bool:
    """Russian written in Latin letters, as opposed to English or a code."""
    if not is_latin(title):
        return False
    words = []
    for token in re.split(r"[\s_\-.,()+\[\]]+", title.lower()):
        if any(c.isalpha() for c in token) and any(c.isdigit() for c in token):
            return False  # "a81f3c9e", "IMG4021": a code, not words
        words += LATIN_WORD.findall(token)
    if not words or sum(map(len, words)) < 4:
        return False
    if any(w in _ENGLISH_WORDS or _ENGLISH_LETTERS.search(w) for w in words):
        return False
    known = sum(1 for w in words
                if w in _SHORT_WORDS or len(w) > 1 and (_is_first_name(w) or russian_word(w)[1]))
    if known == len(words):
        return True
    return known * 2 >= len(words) and any(len(w) > 3 and _RUSSIAN.search(w) for w in words)


_SITE = re.compile(r"(?i)^([a-z]{4,}?)(?:com|ru)[\s_\-.]+(.+)$")


def site_author(stem: str, known: dict):
    """"ivanovcom-beregi-serdce" -> ("Иванов", "beregi-serdce"): a person's own site at the start of a
    name is that person, not a word to translate."""
    match = _SITE.match(stem)
    if not match:
        return "", ""
    name = to_russian(match.group(1).lower())
    name = name[:1].upper() + name[1:]
    if names.norm(name) in known:
        return known[names.norm(name)], match.group(2)
    if re.search(r"(ов|ев|ёв|ин|ко|ян|ук|юк)$", name):
        return name, match.group(2)
    return "", ""


def find_inside(title: str, text: str) -> str:
    """The Russian words of the file that this Latin title spells, as they are written there."""
    wanted = canon(title)
    if len(wanted) < 3:
        return ""
    for line in text.splitlines():
        words = [w.strip(".,;:!?()[]«»\"'—–-") for w in line.split()]
        words = [w for w in words if w]
        for start in range(len(words)):
            built = ""
            for end in range(start, len(words)):
                built = canon(built + canon(words[end]))
                if built == wanted:
                    found = " ".join(words[start:end + 1])
                    if not CYRILLIC.search(found):
                        break
                    if found.isupper():
                        found = found.lower()
                    return found[:1].upper() + found[1:]
                if len(built) >= len(wanted):
                    break
    return ""


def _plain_name(stem: str) -> bool:
    return canon(stem) != "" and not names.is_meaningless(stem)


def russian_title(title: str, inside: str = ""):
    """(Russian title, how) for a title in Latin letters; how is "text" or "letters", ("", "") to keep it.
    inside: what the file itself says (its title field and first pages)."""
    if not is_latin(title) or not _plain_name(title) and " " not in _spaced(title):
        return "", ""
    found = find_inside(title, inside) if inside else ""
    if found:
        return found, "text"
    letters = sum(c.isalpha() for c in inside)
    foreign = letters > 200 and len(CYRILLIC.findall(inside)) < letters * 0.3  # the file itself is not Russian
    if not foreign and is_translit(title):
        return to_russian(title), "letters"
    return "", ""
