"""Names shortened by hand ("Секр. крепк. сна д.2") get their full words, when another name in the
folder or the file's own pictures and speech say what they are. Nothing is guessed: a word that cannot
be confirmed stays as it is and is pointed out."""
import re
from bisect import bisect_left
from pathlib import Path

from .i18n import tr
from . import cancel, glossary, log, names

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
    if len(parts) > 1:  # "орг-ма": the middle of the word left out. "анти-хронь" is a whole word
        return not _zipf(plain) and len(parts[-1]) <= 3
    if len(plain) < 4 or _zipf(plain) >= 2.0 or plain[-1] in "ьй":
        return False
    if len(plain) >= 7 and (_zipf(plain + "ов") or _zipf(plain + "ами")):  # "видеоурок": a whole noun
        return False
    if _zipf(plain) and re.search(r"(ем|ом|ам|ах|ях|оз|ист|изм)$", plain):    # a known word with its ending on
        return False
    return _begins(plain) and (not _zipf(plain) or plain[-1] not in "аеиоуыэюя")


def _surname(written: str) -> bool:
    """"Вербенко": a capital, the ending of a surname and no such ordinary word. Not a cut word."""
    from .translit import _zipf
    return written.istitle() and len(written) > 4 and bool(names.SURNAME_END.search(written)) \
        and _zipf(_plain(written)) < 2.0


def _agreeing(words, at, short):
    """"терпения и долголет" -> "долголетия": the second of two words joined by "и" takes the form of
    the first. Only at the end of a name (before a noun it would be an adjective, which agrees with the
    noun instead) and only when one common word fits."""
    from .translit import _zipf, vocabulary
    if at < 2 or at != len(words) - 1 or len(short) < 6 or _plain(words[at - 1]) != "и":
        return ""
    ending = _plain(words[at - 2])[-1:]
    if not ending or ending not in "яаыи":
        return ""
    dictionary, found = vocabulary()[1], []
    for word in dictionary[bisect_left(dictionary, short):]:
        if not word.startswith(short):
            break
        if len(short) < len(word) <= len(short) + 4 and word.endswith(ending) and _zipf(word) >= 2.8:
            found.append(word)
    return found[0] if len(found) == 1 else ""


def _one_word(a: str, b: str) -> bool:
    """"активных" and "активные": one word in two forms."""
    return len(a) >= 6 and abs(len(a) - len(b)) <= 2 and a[:len(a) - 2] == b[:len(a) - 2]


def _candidates(words, author, after):
    """The places of the words that may be cut short: (place, surely cut short)."""
    for at, written in enumerate(words):
        plain = _plain(written)
        if len(plain) < 3 or plain in SHORT or not re.fullmatch("[а-я-]+", plain) or plain in author:
            continue
        # "Упр. для": the sentence goes on in small letters, so the dot shortens the word
        dotted = written.endswith(".") and len(plain) <= 6 and after[at][:1].islower()
        if not written.endswith(".") and _surname(written):
            continue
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
    full = texts.found[asked]
    # "силы и бодр." -> "бодрости", in the form of the first of the two
    if full.endswith("ость") and at >= 2 and _plain(words[at - 1]) == "и" and _plain(words[at - 2]).endswith(("ы", "я")):
        full = full[:-1] + "и"
    # "Тайна крас. сада" is no "красивое сада": a noun in this form does not stand there
    if full.endswith(("ье", "ие")) and at > 0 and at + 1 < len(words) and _plain(words[at + 1])[-1:] in ("а", "я"):
        return ""
    return full


TOKEN = re.compile(r"[A-Za-zА-Яа-яЁё]+(?:-[A-Za-zА-Яа-яЁё]+)?\.?|\d+")
EXTRA = {"веб", "вебинар"}      # what sort of recording, not part of the course's name


def course_title(stem: str, folder: str, whole=False) -> str:
    """The folder's own spelling of the course, when the shortened name says the same words in the same
    order: "Кулин. секр." in "Кулинарные секреты". '' when it does not."""
    title = " ".join(re.sub(r"\([^)]*\)", " ", names.composed(folder)).split()).strip(" .")
    wanted = TOKEN.findall(re.sub(r"(\d)(?=[^\W\d_]{3,})", r"\1 ", title))
    written = [t for t in TOKEN.findall(stem) if _plain(t) not in EXTRA]
    if not written:
        return ""
    at, matched, shortened = 0, 0, False
    for token in written:
        short = _plain(token)
        while at < len(wanted):
            full = _plain(wanted[at])
            # "очищения" and "очистки": the same root in a long word, in the folder of the course
            if short == full or _fits(short, full) and (len(short) >= 3 or token.endswith(".")) \
                    or _one_word(short, full) or len(short) >= 6 and short[:4] == full[:4] and matched >= 2:
                break
            if full not in SHORT:
                return ""
            at += 1
        else:
            return ""
        shortened = shortened or short != full and (token.endswith(".") or _cut(short))
        matched += short not in SHORT
        at += 1
    if not shortened or matched < 2 or any(_cut(_plain(w)) for w in wanted if not w.isdigit()):
        return ""
    if whole and any(_plain(w) not in SHORT for w in wanted[at:]):  # another folder: every word of it
        return ""
    title = re.sub(r"^([А-ЯЁ])([А-ЯЁ])(?=[а-яё])", lambda m: m.group(1) + m.group(2).lower(), title)
    return title[:1].upper() + title[1:]


def _from_folder(item, rest: str, courses=()):
    """The name written as the folder of the course writes it, or None."""
    head = re.match(rf"(?i){re.escape(item.author)}\.?\s+", rest) if item.author else None
    body = rest[head.end():] if head else rest
    for folder in reversed(Path(item.below).parts):
        title = course_title(body, folder)
        if title:
            return f"{item.author}. {title}" if item.author else title
    # the course may have its folder elsewhere: a file put aside, a second recording
    titles = {title for folder in courses for title in [course_title(body, folder, whole=True)] if title}
    if len(titles) == 1:
        title = titles.pop()
        return f"{item.author}. {title}" if item.author else title
    return None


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
                    elif want == have or _one_word(want, have):
                        context = context or len(want) >= 3 and want not in SHORT
                    elif not _fits(want, have):
                        break
                else:
                    if context:
                        beside.add(found[at - span[0]])
    if beside:
        return beside.pop() if len(beside) == 1 else ""
    if unknown and _agreeing(words, at, short):
        return _agreeing(words, at, short)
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
    courses = sorted({part for item in items for part in Path(item.below).parts})
    people = " ".join({names.surname_of(i.author) for i in items if i.author})
    for item in wanted:
        cancel.check()
        try:
            _write_out(item, stems[id(item)], latin, others, courses, people)
        except Exception:
            log.error(f"writing out the name of {item.shown}")
    series = glossary.series_titles(i.proposed for i in wanted)
    surnames = {names.norm(names.surname_of(i.author)) for i in items if i.author}
    surnames |= {names.norm(part) for i in items for part in Path(i.below).parts if len(part.split()) == 1}
    surnames |= {names.norm(i.path.parent.name) for i in items}
    for item in wanted:
        try:
            _polish(item, series, surnames)
        except Exception:
            log.error(f"tidying the name of {item.shown}")


def _polish(item, series, surnames):
    """The first letter and other small things, and a series written as its initials."""
    suffix = item.path.suffix
    stem = item.proposed[:len(item.proposed) - len(suffix)]
    if names.is_meaningless(stem):
        return
    better = glossary.polish(glossary.initials(stem, series), item.author)
    only = re.fullmatch(r"([А-Яа-яЁё]+)\s*\d{1,2}", better)
    if only and names.norm(only.group(1)) in surnames:  # an author and a number say nothing
        item.needs_reading = item.needs_reading or item.kind == "video"
        item.proposed, item.guess, item.unclear = item.name, True, True
        item.note = tr("ещё не прочитано")
        return
    code = glossary.unknown_code(better)
    if code:
        item.guess, item.note = True, tr("сокращение не раскрыто: {words}", words=code)
    if better == stem or not better:
        return
    item.proposed = names.build_name(item.kind, "", better, suffix)
    item.guess = True
    if not item.note:
        item.note = tr("названия написаны полностью, проверьте")


def _write_out(item, stem, latin, others, courses, people):
    spaced = re.sub(r"(\d)(?=[^\W\d_]{3,})", r"\1 ", stem)      # "5секрет" -> "5 секрет"
    spaced = re.sub(r"\.{2,}", ".", re.sub(r"\s+\.(?=\s|$)", ".", spaced))  # "секрет . здоровья..", stray dots
    spaced = re.sub(r"(?<=[А-Яа-яЁё]{3})\.(?=[а-яё])", ". ", spaced)      # "здор.и" -> "здор. и"
    match = LATIN_DAY.search(spaced)
    agreed = bool(match) and len(latin.get(_plain(LATIN_DAY.sub("", spaced)).strip(" .-"), ())) > 1
    rest, number = day_of(spaced, agreed)
    signed = f"{item.author} {people}"      # a surname is never a cut word, wherever it stands
    better, left = _from_folder(item, rest, courses), []
    if better is None:
        rest, written = glossary.write_out(rest)  # what the sentence itself says comes first
        # then the names of the folders this file lies in, and then any other name
        own = Texts([split_words(re.sub(r"(\d)(?=[^\W\d_]{3,})", r"\1 ", p)) for p in Path(item.below).parts])
        better, _ = full_words(rest, signed, own)
        better, left = full_words(better, signed, others)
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


# words that say what sort of file it is, not what it is about
SERVICE_WORDS = set("вебинар webinar запись урок часть день занятие лекция эфир трансляция зум zoom видео video "
                    "videoplayback копия copy recording meeting".split())
DAY_WRITTEN = re.compile(r"(?i)(?:день|часть|урок)\s*\d")


def meaningful(stem: str, author: str = "") -> bool:
    """Does the name already say what the file is about? Such a name is cleaned and written out, and
    never replaced by what is read inside."""
    from .translit import _zipf
    text = names.clean_stem(stem)
    if names.is_meaningless(text) or not re.search("[а-яё\u0590-\u05ff]", text, re.I) and names.is_code(text):
        return False
    own = set(re.findall(r"\w+", author.lower()))
    words = [w for w in re.findall(r"[^\W\d_]{3,}", text.lower())
             if w not in SERVICE_WORDS and w not in own and w not in names.FIRST_NAMES]
    real = [w for w in words if not re.fullmatch("[а-яё]+", w) or _zipf(w) >= 2.0]
    return len(real) >= (1 if DAY_WRITTEN.search(text) else 2)


def after_reading(item, found) -> bool:
    """The file has been read: can the shortened name be written out now? True when the name is set."""
    rest, number, others = item.cache["short"]
    texts = Texts([split_words(text) for text in (found.title, found.heard) if text], others)
    better, left = full_words(rest, item.author, texts)
    if left and not meaningful(rest, item.author):
        return False
    item.proposed = names.build_name(item.kind, "", with_day(better, number) if number else better, item.path.suffix)
    item.guess, item.unclear = True, False
    item.note = tr("сокращение не раскрыто: {words}", words=", ".join(left)) if left else \
        tr("названия написаны полностью по содержимому, проверьте")
    return True


def keep_day(item):
    """A title taken from the file keeps the day that the old name told."""
    number = item.cache["short"][1]
    stem = Path(item.proposed).stem
    if number and not re.search(rf"(?i)день\s*{number}(?!\d)", stem):
        item.proposed = names.build_name(item.kind, "", with_day(stem, number), item.path.suffix)
