"""Where each file goes: the author's folder, several course folders under one surname."""
import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import names
from .i18n import tr
from .paths import is_link
from .scan import NO_AUTHOR_PDF, NO_AUTHOR_VIDEO, SERVICE_DIRS, COURSERA, excluded


@dataclass
class Move:
    source: Path
    folder: str                 # name of the top-level folder it goes into
    item: object = None         # the file Item; None for a course folder
    new_folder: bool = False
    series: bool = False        # grouped because the names carry one course title


# "День 1", "2-й день", "3й день", "Часть 4", "д.2": where it stands in the name does not matter
UNIT = r"(?:день|часть|урок|занятие|лекция|модуль|вебинар|эфир|day|part|lesson)"
NUMBER = re.compile(rf"(?i)(?<!\w)(?:{UNIT}\s*[№#]?\s*(\d{{1,3}})|"
                    rf"(\d{{1,3}})\s*(?:-?\s*(?:ый|ой|ий|ая|ое|й|я|е))?\s*-?\s*{UNIT}|"
                    rf"(?:д|дн|ч|ур)\.\s*(\d{{1,3}}))(?!\w)")
DATE = re.compile(r"(?i)(?<!\w)от\s*\d[\d.\-]{2,}|(?<!\d)\d{1,2}\.\d{1,2}\.\d{2,4}|\(\d{4}[.\-]\d\d[.\-]\d\d[^)]*\)")
FIRSTS = "|".join(sorted(names.FIRST_NAMES, key=len, reverse=True))


def _word(written: str):
    """(plain word, may be cut short: it ends with a dot, written as it stands)."""
    return re.sub(r"\W+", "", names.norm(written)), written.endswith("."), written


def _same(a, b) -> bool:
    """One word, also when one of the two is shortened: "молод." and "молодости"."""
    return a[0] == b[0] or a[1] and len(a[0]) >= 3 and b[0].startswith(a[0]) \
        or b[1] and len(b[0]) >= 3 and a[0].startswith(b[0])


def _common(left, right) -> int:
    count = 0
    while count < min(len(left), len(right)) and _same(left[count], right[count]):
        count += 1
    return count


@lru_cache(maxsize=4096)
def _signed(surname: str):
    return re.compile(rf"(?i)(?<!\w)(?:(?:[^\W\d_]\.|(?:{FIRSTS})(?!\w))\s*){{0,2}}{re.escape(surname)}(?!\w)[.,]?")


def _parts(item, authors):
    """(number or None, the parts of the name as lists of words), the number and the author taken out."""
    stem = names.clean_stem(Path(item.proposed or item.name).stem)
    # with an initial before it, with only the surname or with none: one course. A big folder has many
    # authors, so only those whose surname is a word of this name are looked for
    for word in set(re.findall(r"[\w\-]+", stem.lower())) if authors else ():
        if word in authors:
            stem = _signed(authors[word]).sub(" | ", stem)
    stem = DATE.sub(" | ", stem)
    stem = re.sub(r"(\d)(?=[^\W\d_]{3,})", r"\1 ", stem)     # "5секрет" -> "5 секрет"
    stem = re.sub(r"\s+\.(?=\s)", ".", stem)                  # "секрет . здоровья"
    match = NUMBER.search(stem)
    number = int(next(g for g in match.groups() if g)) if match else None
    pieces = []
    for piece in re.split(r"\||\s+[-—–.]+\s+|\s*[()]\s*", NUMBER.sub(" | ", stem)):
        words = [w for w in (_word(w.strip("-—–")) for w in piece.split()) if w[0]]
        if not words:
            continue
        pieces.append(words)
        # "Название. Подзаголовок": the part before a full stop may be the title by itself
        pieces += [words[:at + 1] for at, word in enumerate(words[:-1])
                   if word[2].endswith(("!", "?", ":")) or word[2].endswith(".") and _ends_sentence(word, words[at + 1])]
    return number, pieces


def _ends_sentence(word, after) -> bool:
    """The dot of "Форм. здор." shortens a word; the dot of "Название. Подзаголовок" ends a part."""
    from .translit import _zipf
    return _zipf(word[0]) >= 2.0 and after[2][:1].isupper()


def series(items, authors=()):
    """[(course title, its files)]: at least two differently numbered files that carry the same title.
    authors: surnames that may stand in a name and are not part of the title."""
    surnames = {name.lower(): name for name in authors}
    parsed = {id(i): (i, *_parts(i, surnames)) for i in items}
    begins = {}     # the first letters of the first two words of a part -> the parts that start so

    def start(words):
        return words[0][0][:3], words[1][0][:3]

    for key, (_, _, pieces) in parsed.items():
        for words in pieces:
            if len(words) >= 2:
                begins.setdefault(start(words), []).append((words, key))

    candidates = {}  # plain words of a possible title -> the words

    def candidate(words):
        candidates.setdefault(tuple(w[0] for w in words), words)

    for found in begins.values():
        numbered = sorted((f for f in found if parsed[f[1]][1] is not None), key=lambda f: [w[0] for w in f[0]])
        for words, _ in numbered:
            candidate(words)
        for (left, one), (right, other) in zip(numbered, numbered[1:]):
            same = _common(left, right)
            while same and left[same - 1][0] in names.DANGLING:
                same -= 1
            if same >= 3 and one != other:  # "X дома" and "X на работе": the title is the "X"
                candidate(left[:same])

    def holders(words):
        """file -> how its own name spells the title"""
        found = {}
        for other, key in begins.get(start(words), ()):
            if _common(other, words) == len(words):
                found.setdefault(key, other[:len(words)])
        return found

    held = {plain: holders(words) for plain, words in candidates.items()}
    taken, result = set(), []
    def days(plain):
        return len({parsed[key][1] for key in held[plain]} - {None})

    for plain in sorted(candidates, key=lambda p: (-days(p), -len(p), -len(held[p]), p)):
        members = {key: words for key, words in held[plain].items() if key not in taken}
        if len({parsed[key][1] for key in members} - {None}) < 2:
            continue
        # the fullest spelling names the folder
        spelled = max(members.values(), key=lambda words: (sum(len(w[0]) for w in words), -sum(w[1] for w in words)))
        title = " ".join(w[2] for w in spelled).strip(" .,;:!-—–")
        if len(title) < 10 or title.lower().endswith(("ые", "ый", "ая", "яя", "ое")):  # it breaks off
            continue
        taken.update(members)
        title = names.sanitize_length(names.sanitize(title[:1].upper() + title[1:]))
        result.append((title, [parsed[key][0] for key in members]))
    return result


def _unit(item) -> str:
    match = NUMBER.search(names.clean_stem(Path(item.proposed or item.name).stem))
    found = match.group(0).lower() if match else ""
    if "урок" in found or "ур." in found:
        return "Урок"
    return "Часть" if "част" in found or re.search(r"(?<!\w)ч\.", found) else "День"


def _words_of(item, surnames):
    """(number, every word of the name without the author, the date and the day)."""
    number, pieces = _parts(item, surnames)
    words, seen = [], set()
    for piece in pieces:  # a part and the beginnings of it share their words
        if id(piece[0]) not in seen:
            seen.update(map(id, piece))
            words += piece
    return number, words


def _alike_word(a, b) -> bool:
    """One word: equal, shortened, or with one letter slipped."""
    if _same(a, b) or min(len(a[0]), len(b[0])) >= 4 and (a[0].startswith(b[0]) or b[0].startswith(a[0])):
        return True
    short, long = sorted((a[0], b[0]), key=len)
    if len(short) < 5 or len(long) - len(short) > 1:
        return False
    at = next((i for i, (x, y) in enumerate(zip(short, long)) if x != y), len(short))
    return short[at + (len(short) == len(long)):] == long[at + 1:]


def _best(variants) -> str:
    """The spelling to keep: a whole known word before a shortened one, the longer one before the shorter."""
    from .translit import _zipf
    word = max(variants, key=lambda w: (bool(_zipf(w[0])), not w[1], not w[2].isupper(), len(w[0])))
    text = word[2].rstrip(".,:;!?") if not word[1] or _zipf(word[0]) else word[2]
    # a comma that one of the names has is kept: "сердцу, венам"
    return text + "," if any(w[2].endswith(",") for w in variants) else text


def _surnames(folder: Path, items):
    surnames = {names.surname_of(i.author) for i in items if i.author and names.plausible_typed(i.author)}
    return sorted(surnames | {name for name in {folder.name, *(i.path.parent.name for i in items)}
                              if names.WORD.match(name)})


def _within(short, long) -> bool:
    """Every word of the shorter name stands in the longer one, in the same order."""
    rest = iter(long)
    return all(any(_alike_word(a, b) for b in rest) for a in short)


def unify(folder: Path, items):
    """The days of one course get one and the same name: "Автор. Название. День 2"."""
    places = {}
    for item in items:
        if not item.gone and item.kind == "video" and "typed" not in item.cache:
            places.setdefault(item.below, []).append(item)
    for below, here in places.items():
        surnames = _surnames(Path(folder), here)
        table = {name.lower(): name for name in surnames}
        words = {id(i): _words_of(i, table) for i in here}
        units = {id(i): _unit(i) for i in here}
        starts = {id(i): {w[0][:3] for w in words[id(i)][1]} for i in here}
        clusters = []  # numbered files whose whole names say the same, but for slips and shortened words
        alike, starting = {}, {}  # a big folder: compare only names of one length that begin alike
        for item in here:
            own = words[id(item)][1]
            if own:
                starting.setdefault(own[0][0][:3], []).append(item)
        for item in here:
            number, own = words[id(item)]
            if number is None or len(own) < 2:
                continue
            bucket = alike.setdefault((len(own), own[0][0][:3]), [])
            for cluster in bucket:
                first = words[id(cluster[0])][1]
                if len(first) == len(own) and all(map(_alike_word, own, first)):
                    cluster.append(item)
                    break
            else:
                clusters.append([item])
                bucket.append(clusters[-1])
        def days(cluster):
            return {words[id(i)][0] for i in cluster}

        # a day named with one word more or less than the others of its course is a day of that course
        joined = {}     # the course -> the days that were added so
        for main in sorted(clusters, key=len, reverse=True):
            if len(days(main)) < 2 or len(words[id(main[0])][1]) < 4:
                continue
            for other in clusters:
                if other is main or not other or len(other) >= len(main):
                    continue
                short, long = sorted((words[id(other[0])][1], words[id(main[0])][1]), key=len)
                if len(long) - len(short) == 1 and _within(short, long) \
                        and not days(other) & (days(main) | days(joined.get(id(main), []))):
                    joined.setdefault(id(main), []).extend(other)
                    other.clear()
        for cluster in clusters:
            if len(days(cluster)) < 2:
                continue
            more = joined.get(id(cluster), [])
            spelled = " ".join(_best(column) for column in zip(*(words[id(i)][1] for i in cluster)))
            spelled = (spelled[:1].upper() + spelled[1:]).rstrip(" .,")
            authors = {i.author for i in cluster + more if i.author and names.plausible_typed(i.author)} or \
                {s for s in surnames for i in cluster if s.lower() in i.name.lower()}
            author = authors.pop() if len(authors) == 1 else ""
            for item in cluster + more:
                name = names.build_name(item.kind, author, f"{spelled}. {units[id(item)]} {words[id(item)][0]}", item.path.suffix)
                if name != item.proposed:
                    item.proposed, item.guess, item.unclear = name, True, False
                    item.author = author or item.author
                    if "short" not in item.cache:
                        item.note = tr("одно название для серии, проверьте")
                if item in more:     # the series names it: nothing is left to write out or to read for it
                    item.needs_reading = False
                    item.cache.pop("short", None)
                    item.note, item.guess = tr("похоже на серию «{title}», проверьте", title=spelled), True
            first = words[id(cluster[0])][1]
            if len(first) < 4:
                continue
            begins = starts[id(cluster[0])]
            for item in starting.get(first[0][0][:3], ()):  # one word more or less: the same course?
                other = words[id(item)][1]
                # a cheap look first: almost every other name shares too few beginnings of words
                if abs(len(other) - len(first)) > 1 or len(begins - starts[id(item)]) > 1 or item in cluster + more:
                    continue
                if sum(any(_alike_word(a, b) for b in other) for a in first) >= len(first) - 1:
                    item.note, item.guess = tr("похоже на серию «{title}», проверьте", title=spelled), True


def _stems(name: str) -> set:
    return {word[:4] for word in re.findall(r"[^\W\d_]{3,}", names.norm(name))} - {"для", "без", "при", "или", "как"}


def same_course(a: str, b: str, inside=False) -> bool:
    """"Сад и огород" and "Огород и сад", "посадки" and "посадка": one course for a folder.
    inside: one of the two is a folder the file already lies in, where two words in common are enough."""
    left, right = _stems(a), _stems(b)
    small, large = sorted((left, right), key=len)
    if len(small) < 2:
        return False
    if small <= large:
        return inside or len(small) >= 3 or small == large
    return len(small) >= 4 and len(left - right) <= 1 and len(right - left) <= 1


def _at_home(folder_name: str, author: str) -> bool:
    """The chosen folder is this author's own folder: nothing of theirs is sorted into one more inside it."""
    return names.norm(names.surname_of(author)) in names.norm(folder_name).split() \
        and not names.conflicting(author, folder_name)


def _course_head(name: str) -> str:
    head = re.split(r"\s+[-—–]\s+|(?<=\w\w)\.\s+", name)[0].strip()
    return head if head != name else ""


def _directories(folder: Path, patterns):
    return sorted(e.name for e in os.scandir(folder)
                  if e.is_dir(follow_symlinks=False) and not is_link(e.path) and names.norm(e.name) not in SERVICE_DIRS
                  and not COURSERA.search(e.name) and not e.name.startswith((".", "$"))
                  and not excluded(e.name, patterns))


def _main_folder(author: str, directories):
    """The author's existing folder, or ''."""
    surname = names.norm(names.surname_of(author))
    plain = [d for d in directories if not _course_head(d)]
    for wanted in (names.norm(author), surname):
        for directory in plain:
            if names.norm(directory) == wanted:
                return directory
    for directory in plain:
        if names.looks_like_person(directory, {}) and surname in names.norm(directory).split() \
                and not names.conflicting(author, directory):
            return directory
    return ""


def plan(folder: Path, items, patterns, keep_in_root=(), known=None):
    """Moves of files with a known author, and of course folders when one author has several."""
    folder = Path(folder)
    directories = _directories(folder, patterns)

    def stays(*texts):
        lows = [names.norm(t) for t in texts if t]
        return any(names.norm(p) and any(names.norm(p) in low for low in lows) for p in keep_in_root)

    courses = {}
    for directory in directories:
        head = _course_head(directory)
        if head and names.looks_like_person(head, known or {}):
            courses.setdefault(names.norm(names.surname_of(head)), []).append((directory, head))

    moves, planned = [], {}
    wanted = [i for i in items if not i.gone and i.kind != "other" and i.author]
    authors = [i.author for i in wanted] + [head for group in courses.values() for _, head in group]

    namesakes = {}  # surname -> the different ways it is signed; a big folder repeats each many times
    for other in set(authors):
        namesakes.setdefault(names.norm(names.surname_of(other)), []).append(other)

    @lru_cache(maxsize=None)
    def shared(author):
        """Another person with the same surname is about: a folder named by surname would mix them."""
        return any(names.conflicting(author, other) for other in namesakes.get(names.norm(names.surname_of(author)), ()))

    main_folder = lru_cache(maxsize=None)(lambda author: _main_folder(author, directories))

    def target(author):
        existing = main_folder(author)
        by_surname = names.norm(existing) == names.norm(names.surname_of(author))
        if existing and not (by_surname and shared(author)):
            return existing, False
        name = author if shared(author) else names.surname_of(author)
        planned.setdefault(names.norm(name), names.sanitize(name))
        return planned[names.norm(name)], True

    for key, group in sorted(courses.items()):
        if len(group) < 2 or any(stays(d, head) or _at_home(folder.name, head) for d, head in group):
            continue
        if any(names.conflicting(a, b) for _, a in group for _, b in group):
            continue
        name, new = target(group[0][1])
        if not excluded(name, patterns) and not stays(name):
            moves += [Move(folder / d, name, None, new) for d, _ in group]

    for item in wanted:
        if item.below or _at_home(folder.name, item.author) or stays(item.name, item.proposed, item.author):
            continue
        name, new = target(item.author)
        if name and not excluded(name, patterns) and not stays(name):
            moves.append(Move(item.path, name, item, new))
    return moves + _series_moves(folder, items, patterns, keep_in_root, target)


def _series_moves(folder: Path, items, patterns, keep_in_root, target):
    """Files of one course go into one folder: at the top a new one, inside a folder a folder within it."""
    # a name that is kept at the top does not forbid tidying inside that author's own folder
    kept = [names.norm(p) for p in keep_in_root if names.norm(p) and names.norm(p) not in names.norm(folder.name)]

    def stays(*texts):
        return any(p in names.norm(t) for p in kept for t in texts if t)

    places, moves = {}, []
    for item in items:
        if not item.gone and item.kind != "other":
            places.setdefault(item.below, []).append(item)
    for below, here in sorted(places.items()):
        base = folder / below
        surnames = {names.surname_of(i.author) for i in here if i.author}
        surnames |= {name for name in (folder.name, base.name) if names.WORD.match(name)}
        for title, members in series(here, sorted(surnames)):
            authors = {i.author for i in members if i.author}
            if not below:  # another author's files are already on the way to that author's folder
                members = [i for i in members if not i.author or _at_home(folder.name, i.author)]
                authors = {a for a in authors if not _at_home(folder.name, a)}
            members = [i for i in members if not stays(i.name, i.proposed)]
            if excluded(title, patterns) or stays(title):
                continue
            if below and any(same_course(part, title, inside=True) for part in Path(below).parts):
                continue  # they already lie in the folder of this course, or deeper inside it
            there = [d for d in sorted(os.listdir(base)) if (base / d).is_dir()
                     and (names.norm(d) == names.norm(title) or same_course(d, title))]
            if not below and len(authors) == 1 and members:
                name, new = target(authors.pop())
            elif there and members:  # the course has its folder: it is used, no second one beside it
                name, new = os.path.join(below, there[0]), False
            elif len(members) < 2:
                continue
            else:
                name, new = os.path.join(below, title), True
            moves += [Move(i.path, name, i, new, True) for i in members]
    return moves


def plan_no_author(folder: Path, items, kind: str, keep_in_root=()):
    name = NO_AUTHOR_VIDEO if kind == "video" else NO_AUTHOR_PDF
    exists = (Path(folder) / name).is_dir()
    return [Move(i.path, name, i, not exists) for i in items
            if not i.gone and i.kind == kind and not i.author
            and not any(names.norm(p) and names.norm(p) in names.norm(i.name) for p in keep_in_root)]
