"""Names shortened by hand ("Секр. крепк. сна д.2") get their full words, when another name in the
folder or the file's own pictures and speech say what they are. Nothing is guessed: a word that cannot
be confirmed stays as it is and is pointed out."""
import re
from pathlib import Path

from .i18n import tr
from . import cancel, names

WORD = re.compile(r"[A-Za-zА-Яа-яЁё]+(?:-[A-Za-zА-Яа-яЁё]+)?\.?")
DAY = re.compile(r"(?<![\w])(?:[Дд]|дн|Дн)\s?\.?\s?(\d{1,2})(?!\w)\.*")
LATIN_DAY = re.compile(r"(?<![\w])D\s?(\d{1,2})(?!\w)\.*")  # "D3" is also a vitamin: a second file must agree
SHORT = set("и в во на с со к ко о об у а но от до по за из не ни".split())


def _plain(word: str) -> str:
    return word.lower().replace("ё", "е").rstrip(".")


def _fits(short: str, full: str) -> bool:
    """"крепк" fits "крепкого"; "орг-ма" fits "организма"."""
    if "-" in short:
        head, _, tail = short.partition("-")
        return "-" not in full and len(full) > len(head) + len(tail) and full.startswith(head) and full.endswith(tail)
    return len(full) > len(short) and full.startswith(short)


def _cut(plain: str) -> bool:
    """Not a word as it stands, but the beginning of one: "улучш", "крепк"; "орг-ма"."""
    from .translit import _begins, _zipf
    parts = plain.split("-")
    if len(parts) > 1:  # two whole words with a hyphen are no shortening
        return not _zipf(plain) and not all(len(p) > 3 and _zipf(p) for p in parts)
    if len(plain) < 4 or _zipf(plain) >= 2.0:
        return False
    return not _zipf(plain) or plain[-1] not in "аеиоуыэюяй" and _begins(plain)


def _candidates(words, author, after):
    """The places of the words that may be cut short: (place, surely cut short)."""
    for at, written in enumerate(words):
        plain = _plain(written)
        if len(plain) < 3 or plain in SHORT or not re.fullmatch("[а-я-]+", plain) or plain in author:
            continue
        # "Упр. для": the sentence goes on in small letters, so the dot shortens the word
        dotted = written.endswith(".") and len(plain) <= 6 and after[at][:1].islower()
        unknown = _cut(plain) or dotted
        if unknown or written.endswith("."):
            yield at, unknown


class Texts:
    """The words of many names and readings, found quickly by the first letters of a word."""

    def __init__(self, texts=(), base=None):
        self.base, self.starts, self.found = base, {}, {}
        for text in {tuple(words): words for words in texts}.values():     # each different name once
            for word in text:
                self.starts.setdefault(word[:3], {})[id(text)] = text

    def with_word(self, beginning: str):
        """Those that hold a word starting so."""
        own = list(self.starts.get(beginning[:3], {}).values())
        return own + self.base.with_word(beginning) if self.base else own


def _completion(words, at, unknown, texts):
    """The full word when the texts leave no doubt, '' otherwise."""
    asked = (tuple(words[max(0, at - 2):at + 3]), min(at, 2), unknown)
    if asked not in texts.found:
        texts.found[asked] = _search(words, at, unknown, texts)
    return texts.found[asked]


def _search(words, at, unknown, texts):
    short = _plain(words[at])
    texts = texts.with_word(short.partition("-")[0])
    beside = set()  # found next to the same neighbours
    for span in ((at - 2, at), (at - 1, at), (at, at + 1), (at, at + 2)):
        if span[0] < 0 or span[1] >= len(words):
            continue
        wanted = [_plain(w) for w in words[span[0]:span[1] + 1]]
        for text in texts:
            for start in range(len(text) - len(wanted) + 1):
                found = text[start:start + len(wanted)]
                context = False
                for place, (want, have) in enumerate(zip(wanted, found), span[0]):
                    if place == at:
                        if not _fits(want, have):
                            break
                    elif want == have:
                        context = context or len(want) >= 3 and want not in SHORT
                    elif not _fits(want, have):
                        break
                else:
                    if context:
                        beside.add(found[at - span[0]])
    if beside:
        return beside.pop() if len(beside) == 1 else ""
    if not unknown or len(short) < 4:
        return ""
    anywhere = {word for text in texts for word in text if _fits(short, word)}
    return anywhere.pop() if len(anywhere) == 1 else ""


def split_words(text: str):
    return [_plain(w) for w in WORD.findall(text)]


def full_words(stem: str, author: str, texts):
    """(the stem with the words that could be confirmed written out, the ones left unresolved)."""
    found = list(WORD.finditer(stem))
    words = [m.group(0) for m in found]
    changes, left = [], []
    after = [stem[m.end():].lstrip(" .") for m in found]
    for at, unknown in _candidates(words, _plain(author), after):
        full = _completion(words, at, unknown, texts)
        if not full:
            if unknown:
                left.append(words[at].rstrip("."))
            continue
        written = words[at].rstrip(".")
        full = full.upper() if written.isupper() and len(written) > 1 else \
            full.capitalize() if written[:1].isupper() else full
        changes.append((found[at].span(), full))
    for (start, end), full in reversed(changes):
        gap = " " if stem[end:end + 1].isalpha() else ""
        stem = stem[:start] + full + gap + stem[end:]
    return stem, left


def with_day(stem: str, number: str) -> str:
    """"Жизнь. День 1": the day written out, after the title."""
    rest = re.sub(r"\s{2,}", " ", stem).strip(" .,;-—–")
    return f"{rest}. День {number}" if rest else f"День {number}"


def day_of(stem: str, latin: bool):
    """(the stem without a shortened day mark, the number) or (stem, None)."""
    for pattern in (DAY, LATIN_DAY) if latin else (DAY,):
        match = pattern.search(stem)
        if match and "витамин" not in stem[:match.start()].lower()[-12:]:
            return stem[:match.start()] + " " + stem[match.end():], match.group(1)
    return stem, None


def fix(items):
    """Writes out shortened days and words in the proposed names of videos and books."""
    wanted = [i for i in items if not i.gone and i.kind != "other" and "typed" not in i.cache]
    stems = {id(i): i.proposed[:len(i.proposed) - len(i.path.suffix)] for i in wanted}
    others = Texts([split_words(stem) for stem in stems.values()])  # a cut word cannot confirm itself
    # "Жизнь D1" and "Жизнь D2": the same name with two numbers says that D is the day
    latin = {}
    for stem in stems.values():
        match = LATIN_DAY.search(stem)
        if match:
            latin.setdefault(_plain(LATIN_DAY.sub("", stem)).strip(" .-"), set()).add(match.group(1))
    for item in wanted:
        cancel.check()
        stem = stems[id(item)]
        spaced = re.sub(r"(\d)(?=[^\W\d_]{3,})", r"\1 ", stem)      # "5секрет" -> "5 секрет"
        spaced = re.sub(r"\.{2,}", ".", re.sub(r"\s+\.(?=\s|$)", ".", spaced))  # "секрет . здоровья..", stray dots
        match = LATIN_DAY.search(spaced)
        agreed = bool(match) and len(latin.get(_plain(LATIN_DAY.sub("", spaced)).strip(" .-"), ())) > 1
        rest, number = day_of(spaced, agreed)
        better, left = full_words(rest, item.author, others)
        if number:
            better = with_day(better, number)
        if left:
            item.cache["short"] = (rest, number, others)
            item.needs_reading = item.needs_reading or item.kind == "video"
            item.note, item.guess = tr("сокращение не раскрыто: {words}", words=", ".join(left)), True
        if better != stem:
            item.proposed = names.build_name(item.kind, "", better, item.path.suffix)
            item.guess, item.unclear = True, False
            if not left:
                item.note = tr("названия написаны полностью, проверьте")


def after_reading(item, found) -> bool:
    """The file has been read: can the shortened name be written out now? True when the name is set."""
    rest, number, others = item.cache["short"]
    texts = Texts([split_words(text) for text in (found.title, found.heard) if text], others)
    better, left = full_words(rest, item.author, texts)
    if left:
        # a name that says nearly everything stays: a title from the pictures could say less
        if len(left) == 1 and len(WORD.findall(rest)) >= 3:
            item.note, item.guess = tr("сокращение не раскрыто: {words}", words=left[0]), True
            return True
        return False
    item.proposed = names.build_name(item.kind, "", with_day(better, number) if number else better, item.path.suffix)
    item.guess, item.unclear = True, False
    item.note = tr("названия написаны полностью по содержимому, проверьте")
    return True


def keep_day(item):
    """A title taken from the file keeps the day that the old name told."""
    number = item.cache["short"][1]
    stem = Path(item.proposed).stem
    if number and not re.search(rf"(?i)день\s*{number}(?!\d)", stem):
        item.proposed = names.build_name(item.kind, "", with_day(stem, number), item.path.suffix)
