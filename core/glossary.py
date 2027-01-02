"""The shortenings that course names are full of ("оздор.", "позв.", "кот."). The folder's other names
cannot always say what they stand for, so these are written out by what stands beside them, in the form
the sentence asks for. Every such name is offered for checking, never ticked."""
import re

from . import names

WORD = re.compile(r"[A-Za-zА-Яа-яЁё]+(?:-[A-Za-zА-Яа-яЁё]+)?\.?")

# after one of these the next noun stands in the genitive: "план избавления", "формула здоровья"
GOVERNS = set("план плана способ способы методы метод секреты техники практика формула щит для без от после "
              "быстрого основы правила ключ".split())
BEFORE_JOINTS = set("для восстановление восстановления оздоровление оздоровления формула лечение лечения "
                    "здоровье укрепление исцеление очищение".split())


def _governs(prev):
    return prev in GOVERNS or prev.startswith("форм")  # "форм." is "формула", cut short itself


def _treats(prev):
    """"Исцеление", "восстан.", "лечен.": the joints after it are "суставов"."""
    return prev in BEFORE_JOINTS or prev.startswith(("исцел", "восстан", "оздоровл", "лечен", "укрепл", "очищ",
                                                     "форм"))


def _joints(prev, prev2, nxt):
    return "суставов" if prev.endswith("ых") or _treats(prev) else "суставы"


def _spine(prev, prev2, nxt):
    if prev == "и":
        return "позвоночника" if prev2.endswith("ов") else "позвоночник"
    return "позвоночника" if _treats(prev) else "позвоночник"


def _healthy(prev, prev2, nxt):
    """"здор.": "здоровья", or the adjective in the form of the noun after it."""
    word, genitive = nxt.lower(), _governs(prev)
    if not nxt or nxt[:1].isupper():
        return "здоровья"
    if word.startswith("нервн"):
        return "здоровой" if genitive or word.endswith("ой") else "здоровая"
    if word.startswith("сердц"):
        return "здорового" if genitive or word == "сердца" else "здоровое"
    if word.startswith(("суст", "сосуд", "вен")):
        return "здоровых" if genitive or word.endswith("ов") else "здоровые"
    return "здоровья"


def _which(prev, prev2, nxt):
    if prev.endswith(("а", "я")) and not prev.endswith(("ия", "ья")):
        return "которая"
    if prev.endswith(("ы", "и", "ов", "ий", "ей", "ия", "ья")):
        return "которые"
    return "которое" if prev.endswith(("о", "е")) else "который"


def _vessels(prev, prev2, nxt):
    if nxt.lower().startswith("недостат"):
        return "сосудистая"
    return "сосудов" if _governs(prev) or prev == "и" and prev2 in ("вен", "сердца", "сосудов") \
        or prev.endswith("ых") else "сосуды"


def _nervous(prev, prev2, nxt):
    return "нервной" if prev.endswith(("ой", "ы")) or _treats(prev) else "нервная"


def _by_case(plain, genitive):
    return lambda prev, prev2, nxt: genitive if _governs(prev) else plain


# the shortening: (needs its dot, what it stands for; None when the neighbours do not tell)
WORDS = {
    "озд": (False, lambda p, p2, n: "оздоровительных" if n.lower().startswith("практик") else "оздоровления"),
    "оздор": (False, lambda p, p2, n: "оздоровительных" if n.lower().startswith("практик") else "оздоровления"),
    "секр": (True, lambda p, p2, n: "секретных" if n.lower() in ("методов", "способов", "точек") else
             "секретные" if n.lower().startswith(("метод", "способ", "точк")) else "секреты"),
    "нов": (True, lambda p, p2, n: "новые" if n.lower().startswith(("секр", "метод", "способ")) else None),
    "избавл": (False, _by_case("избавление", "избавления")),
    "изб": (True, lambda p, p2, n: ("избавления" if _governs(p) else "избавление") if n.lower() == "от" else None),
    "восстан": (False, _by_case("восстановление", "восстановления")),
    "возрожд": (False, _by_case("возрождение", "возрождения")),
    "здор": (True, _healthy),
    "нервн": (True, _nervous),
    "сист": (True, lambda p, p2, n: "системы" if p.endswith("ой") else "система"),
    "суст": (False, _joints),
    "сустав": (True, _joints),
    "позв": (False, _spine),
    "позвон": (False, _spine),
    "позвоночн": (False, _spine),
    # "сосуд" alone is a whole word: it is cut short only in "сердца и сосуд" and "сосуд. недостат."
    "сосуд": (False, lambda p, p2, n: _vessels(p, p2, n) if p == "и" or n.lower().startswith("недостат") else None),
    "сос": (True, lambda p, p2, n: _vessels(p, p2, n) if p == "и" and p2 in ("вен", "сердца", "сердце") else None),
    "недостат": (False, lambda p, p2, n: "недостаточность"),
    "биолог-акт": (False, lambda p, p2, n: "биологически активные"),
    "использ": (False, lambda p, p2, n: "использование"),
    "пошаг": (False, lambda p, p2, n: "пошаговый" if n.lower() == "план" else None),
    "диагн": (False, lambda p, p2, n: "диагностика"),
    "экспресс-диагн": (False, lambda p, p2, n: "экспресс-диагностика"),
    "кот": (True, _which),
    "упр": (False, lambda p, p2, n: "упражнения" if n.lower() in ("для", "от", "на", "при") else None),
    "рег": (False, lambda p, p2, n: "регистрации" if p == "после" else None),
    "укр": (False, lambda p, p2, n: "на украинском" if not n else None),
}


def write_out(stem: str):
    """(the stem with the known shortenings written out, the shortenings that were written out)."""
    found = list(WORD.finditer(stem))
    words, done, changes = [m.group(0).rstrip(".").lower().replace("ё", "е") for m in found], set(), []
    for at, match in enumerate(found):
        written = match.group(0)
        entry = WORDS.get(words[at])
        if not entry or entry[0] and not written.endswith("."):
            continue
        nxt = found[at + 1].group(0).rstrip(".") if at + 1 < len(found) else ""
        full = entry[1](words[at - 1] if at else "", words[at - 2] if at > 1 else "", nxt)
        if not full:
            continue
        done.add(words[at])
        comma = words[at] == "кот" and at > 0 and not stem[:match.start()].rstrip().endswith(",")
        words[at] = full  # the words after it agree with it
        bare = written.rstrip(".")
        if bare.isupper() and len(bare) > 1:
            full = full.upper()
        elif bare[:1].isupper():
            full = full[:1].upper() + full[1:]
        after = stem[match.end():].lstrip()
        # a dot that ends a sentence stays: "Секреты здор. Суставы..."
        if written.endswith(".") and after[:1].isupper():
            full += "."
        changes.append((match.span(), full, comma))
    for (start, end), full, comma in reversed(changes):
        gap = " " if stem[end:end + 1].isalpha() else ""
        head = stem[:start].rstrip() + ", " if comma else stem[:start]
        stem = head + full + gap + stem[end:]
    return stem, done


def _initials_of(series, letters):
    titles = {title for title in series if "".join(w[0] for w in title.split()).upper() == letters}
    return titles.pop() if len(titles) == 1 else ""


def series_titles(stems):
    """{"жемчужина молодости": as written}: two words that begin the names of several files."""
    begun = {}
    for stem in stems:
        match = re.match(r"([А-Яа-яЁё]{4,}) ([А-Яа-яЁё]{4,})", stem)
        if match:
            begun.setdefault(match.group(0).lower(), []).append(match.group(0))
    # of the ways it is written: with capitals, and not all of them
    return {key: max(found, key=lambda t: (not t.isupper(), sum(c.isupper() for c in t), t))
            for key, found in begun.items() if len(found) > 1}


def initials(stem: str, series: dict) -> str:
    """"ЖМ бонус ..." in a folder with several "Жемчужина Молодости ..." files."""
    match = re.match(r"([А-ЯЁ]{2,3})(?=\s)", stem)
    if not match or match.group(1) in ("ЖКТ", "ОРВИ", "ОРЗ", "МК"):
        return stem
    title = _initials_of(series, match.group(1))
    if not title:
        return stem
    words = series[title].split()
    written = " ".join(w.capitalize() if w.isupper() else w[:1].upper() + w[1:] for w in words)
    rest = stem[match.end():].strip()
    return f"{written}. {rest[:1].upper()}{rest[1:]}"


def unknown_code(stem: str) -> str:
    """"ПЗ Пре 1": two capitals that stand for a course no other name spells out."""
    from .translit import _zipf
    match = re.match(r"([А-ЯЁ]{2})\s+\S", stem)
    if not match or match.group(1) == "МК" or _zipf(match.group(1).lower()) >= 4.5:
        return ""
    return match.group(1)


def polish(stem: str, author: str = "") -> str:
    """Small things of a name written in a hurry: the first letter, a number stuck to a word, a space
    that is missing after a comma or a bracket, a bracket that was never opened, a date in two halves."""
    text = re.sub(r"(?<=[А-Яа-яЁё]{4})(?=\d\b)", " ", stem)
    text = re.sub(r",(?=[^\W\d_])", ", ", text)
    text = re.sub(r"\)(?=[^\W\d_])", ") ", text)
    if "(" not in text:
        text = text.replace(")", "")
    text = re.sub(r"(?<!\d)(\d{1,2})\. (0[1-9]|1[0-2])(?!\d)", r"\1.\2", text)
    # a new sentence; shortened words end in a consonant ("очищен."), so the dot after them is not one
    text = re.sub(r"(?<=[а-яё]{4}[аеёиоуыэюяй]\. )[а-яё]", lambda m: m.group(0).upper(), text)
    head = 0
    if author and text.startswith(author):
        head = len(author)
        head += len(text[head:]) - len(text[head:].lstrip(" .-—–"))
    if re.match(r"[а-яё]", text[head:]):
        text = text[:head] + text[head].upper() + text[head + 1:]
    return names.one_dot(" ".join(text.split()))
