"""The top level of the folder: which files we look at, which we leave alone, which are new."""
import fnmatch
import os
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .i18n import tr
from . import cancel, content, log, meta, names, translit
from .paths import is_link

TEMP_EXT = {".crdownload", ".part", ".partial", ".tmp", ".download", ".opdownload", ".aria2", ".ytdl", ".lnk"}
COURSERA = re.compile(r"(coursera|^_?[0-9a-f]{32}_|_mp4_\d|_pdf_m)", re.I)
NO_AUTHOR_VIDEO = "Под вопросом"
NO_AUTHOR_PDF = "Книги для сортировки"
SERVICE_DIRS = {names.norm(n) for n in (NO_AUTHOR_VIDEO, NO_AUTHOR_PDF, "_rename", "Telegram Desktop", "Видео",
                                        "Книги", "Музыка", "Фото", "Документы", "Программы", "Новая папка", "Разное")}


@dataclass
class Item:
    path: Path
    size: int
    mtime: float
    ctime: float
    kind: str                       # video, pdf, other
    new: bool = True
    author: str = ""
    proposed: str = ""              # the new file name; equals the current one when nothing changes
    note: str = ""
    guess: bool = False             # the program is not sure: the row starts without a tick
    unclear: bool = False           # the name says nothing at all: nothing is offered until it is read
    needs_reading: bool = False     # the name does not say what is inside: the file itself is read
    heard: str = ""                 # what was read from the file itself
    seen: bool = False              # the file itself has been read
    broken: str = ""                # why it cannot be used: empty, or it does not open
    gone: bool = False              # deleted or moved away
    moved: bool = False             # gone from the top level, but still on the disk at .path
    below: str = ""                 # the folder inside the chosen one where it lies; "" at the top
    cache: dict = field(default_factory=dict)

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def shown(self) -> str:
        return os.path.join(self.below, self.name) if self.below else self.name

    @property
    def key(self) -> str:
        """How the file is remembered between runs."""
        return self.shown.replace(os.sep, "/")


def excluded(name: str, patterns) -> bool:
    low = name.lower()
    if low == "desktop.ini" or low.endswith(".exe") or low.startswith("~$") or COURSERA.search(name):
        return True
    if re.search(r"_links_.*\.txt$", low):
        return True
    return named(name, patterns)


def named(name: str, patterns) -> bool:
    """Does one of the person's own exclusions match?"""
    low = name.lower()
    for pattern in patterns:
        pattern = pattern.strip().lower()
        if not pattern:
            continue
        if ("*" in pattern or "?" in pattern) and fnmatch.fnmatch(low, pattern):
            return True
        if pattern in low:
            return True
    return False


def kind_of(path: Path) -> str:
    ext = path.suffix.lower()
    return "video" if ext in names.VIDEO_EXT else "pdf" if ext in names.PDF_EXT else "other"


def is_hidden(entry) -> bool:
    attributes = getattr(entry.stat(follow_symlinks=False), "st_file_attributes", 0)
    return entry.name.startswith(".") or bool(attributes & 0x6)  # hidden or system


def author_folders(folder: Path, patterns) -> dict:
    """norm(name) -> name for every author that already has a folder at the top level."""
    known = {}
    for entry in os.scandir(folder):
        if not entry.is_dir(follow_symlinks=False) or is_link(entry.path) or names.norm(entry.name) in SERVICE_DIRS \
                or COURSERA.search(entry.name) or entry.name.startswith((".", "_", "$")):
            continue
        head = re.split(r"\s+[-—–]\s+|(?<=\w\w)\.\s+", entry.name)[0].strip()
        words = head.split()
        is_course = head != entry.name
        single = len(words) == 1 and names.WORD.match(head) and names.norm(head) not in names.NOT_NAMES
        # a one-word folder counts when it reads like a surname or holds files signed with that word
        if names.looks_like_person(head, {}) or single and _signed_files(entry.path, head):
            known[names.norm(head)] = head
            surname = names.surname_of(head)
            if not is_course or names.norm(surname) not in known:
                known[names.norm(surname)] = surname if len(words) > 1 else head
    return known


def folder_author(folder: Path) -> dict:
    """The chosen folder may be one author's own ("вербак"): that word at the start of a name is the
    author, though no dot or dash follows it. Only an uncommon word shaped like a surname counts."""
    word = folder.name.strip().lower()
    if re.fullmatch(r"[а-яё-]{5,}", word) and names.SURNAME_END.search(word) and translit._zipf(word) < 2.5:
        return {names.norm(word): word.capitalize()}
    return {}


def _signed_files(folder: str, author: str) -> bool:
    """Only reads the names: is there a video or PDF called "Author. ..." or "Author - ..."?"""
    try:
        with os.scandir(folder) as entries:
            return any(names.norm(e.name).startswith((names.norm(author) + ". ", names.norm(author) + " - "))
                       and kind_of(Path(e.name)) != "other" for e in entries)
    except OSError:
        return False


def filed(folder: Path):
    """Files that already lie in the subfolders. They are only read, to find exact copies at the top."""
    from . import onkey  # onkey imports this module
    for relative, size in onkey.walk(folder, []):
        if "/" in relative:
            path = Path(folder) / relative
            try:
                stat = path.stat()
            except OSError:
                continue
            yield Item(path, size, stat.st_mtime, stat.st_ctime, kind_of(path), gone=True, moved=True)


def _hidden_folder(path: Path) -> bool:
    try:
        attributes = getattr(os.lstat(path), "st_file_attributes", 0)
    except OSError:
        return True
    return path.name.startswith(".") or bool(attributes & 0x6)  # hidden or system


def below(folder: Path, patterns, known: dict, processed: dict, progress=None):
    """The files in the folders inside the chosen one. Videos and books get a new name where they lie:
    nothing is ever moved out of its folder. Returns (items to name, files that are only compared for
    copies, names left alone)."""
    from . import onkey  # onkey imports this module
    folder = Path(folder)
    media, others, skipped, unreadable, hidden = [], [], [], [], {}
    for relative, _ in onkey.walk(folder, [], unreadable):
        if "/" not in relative:
            continue
        cancel.check()
        path = folder / relative
        parts = relative.split("/")
        inside = [folder.joinpath(*parts[:depth]) for depth in range(1, len(parts))]
        if any(hidden.setdefault(p, _hidden_folder(p)) for p in inside) \
                or any(part.lower().endswith("_files") for part in parts[:-1]):
            continue
        if progress:
            progress(tr("Читаю: {name}", name=relative), 0, 0)
        try:
            stat = path.stat()
            item = Item(path, stat.st_size, stat.st_mtime, stat.st_ctime, kind_of(path))
            mine = item.kind != "other" and not any(excluded(part, patterns) for part in parts)
            if mine:
                with open(path, "rb") as stream:
                    stream.read(1)
        except OSError:
            skipped.append(f"{relative}: {tr('не удалось прочитать файл')}")
            continue
        if not mine:
            item.gone = item.moved = True
            others.append(item)
            if item.kind != "other":
                skipped.append(relative)
            continue
        item.below = str(Path(*parts[:-1]))
        item.new = processed.get(item.key) != [stat.st_size, int(stat.st_mtime)]
        propose(item, known)
        if named(item.author, patterns) or named(item.proposed, patterns):
            item.gone = item.moved = True
            others.append(item)
            skipped.append(relative)
            continue
        media.append(item)
    skipped += [f"{relative}: {tr('не удалось прочитать файл')}" for relative in unreadable]
    return media, others, skipped


def scan(folder: Path, patterns, processed: dict, progress=None):
    """Returns (items, skipped names, known authors)."""
    folder = Path(folder)
    known = {**folder_author(folder), **author_folders(folder, patterns)}
    items, skipped = [], []
    entries = sorted(os.scandir(folder), key=lambda e: e.name.lower())
    for number, entry in enumerate(entries):
        cancel.check()
        if progress:
            progress(tr("Читаю: {name}", name=entry.name), number, len(entries))
        try:  # one file that vanishes or is locked must not stop the whole scan
            if not entry.is_file(follow_symlinks=False) or is_hidden(entry):
                continue
            path = Path(entry.path)
            if path.suffix.lower() in TEMP_EXT or excluded(entry.name, patterns):
                skipped.append(entry.name)
                continue
            stat = entry.stat()
            with open(path, "rb") as stream:
                stream.read(1)
        except OSError:
            skipped.append(f"{entry.name}: {tr('не удалось прочитать файл')}")
            continue
        item = Item(path, stat.st_size, stat.st_mtime, stat.st_ctime, kind_of(path))
        item.new = processed.get(entry.name) != [stat.st_size, int(stat.st_mtime)]
        propose(item, known)
        if named(item.author, patterns) or named(item.proposed, patterns):
            skipped.append(entry.name)  # "never touch" also covers what the file would be called
            continue
        items.append(item)
    return items, skipped, known


def _russian_stem(item: Item, raw: str):
    """(the name in Russian, where it came from) for a name typed in Latin letters."""
    stem = names.clean_stem(raw)
    if not translit.is_latin(stem) or names.is_meaningless(stem) and "_" not in raw:
        return "", ""
    inside = ""
    if item.kind == "pdf":
        info = meta.pdf_info(item.path)
        inside = info["title"] + "\n" + info["text"]
    russian, how = translit.russian_title(stem, inside)
    return ("", "") if names.is_meaningless(russian) else (russian, how)


def _written_title(path: Path):
    """(title, is the document in Russian, is it the PDF's own title field) for a PDF whose name says
    nothing."""
    info = meta.pdf_info(path)
    field = info["title"]
    letters = sum(c.isalpha() for c in info["text"])
    russian = letters > 30 and len(translit.CYRILLIC.findall(info["text"])) > letters * 0.5
    good = len(field) > 5 and " " in field and not meta.GARBAGE.search(field) and not names.is_code(field)
    title = field if good else meta.pdf_heading(path)
    return names.trim_dangling(content.tidy(title)) if title else "", russian, bool(good)


def propose(item: Item, known: dict):
    try:
        _propose(item, known)
        if item.kind != "other":
            _make_readable(item)
    except Exception:  # this file keeps its name; the others get theirs
        log.error(f"naming {item.shown}")
        item.proposed, item.author, item.guess, item.unclear, item.needs_reading = item.name, "", False, False, False
        item.note = tr("не удалось разобрать название, подробности в журнале")
        return
    if item.kind == "other":
        return
    stem = item.proposed[:len(item.proposed) - len(item.path.suffix)]
    if names.unescape(stem) != stem:  # nothing else to change, but "&quot;" does not belong in a name
        item.proposed = names.sanitize(names.unescape(stem)) + item.path.suffix.lower()
        item.note = item.note or tr("лишние значки из названия убраны")


def _make_readable(item: Item):
    suffix = item.path.suffix
    stem = item.proposed[:len(item.proposed) - len(suffix)]
    better = names.sanitize_length(names.sanitize(names.readable(stem)))
    if better and better != stem:
        item.proposed = better + suffix.lower()
        item.note = item.note if item.note and item.note != tr("автор не найден") else \
            tr("название приведено в порядок, проверьте")
        item.guess = True


def _propose(item: Item, known: dict):
    item.proposed, item.author, item.note, item.guess = names.composed(item.name), "", "", False
    item.unclear = item.needs_reading = False
    if item.kind == "other":
        return
    written = names.composed(item.path.stem)
    site, rest = translit.site_author(written, known)  # "ivanovcom-..." is Иванов's own site
    raw = rest or written
    russian, how = _russian_stem(item, raw)  # "aptechka" -> "Аптечка"
    stem = russian or raw
    code = not russian and names.is_code(raw)
    if item.kind == "pdf":
        author, title, note, item.guess = meta.pdf_author_title(item.path, known, stem)
    else:
        author, title = names.split_author_title(stem, "video", known)
        note = tr("из имени файла") if author else ""
        speaker = "" if author else names.speaker_in_label(item.path.stem)
        if speaker:  # "запись вебинара Светланы ...": who it is, but not yet what about
            date = re.search(r"\d{4}[.\-]\d\d[.\-]\d\d|\d\d\.\d\d(?:\.\d{4})?", item.path.stem)
            # a file name: Russian like the rest of the name, whatever the window speaks
            title = " ".join(filter(None, ["Вебинар", date and date.group(0)]))
            author, note = speaker, tr("докладчик из имени файла, проверьте")
            item.guess = item.needs_reading = True
    if site and not author:
        author, note, item.guess = site, tr("автор из адреса сайта в имени, проверьте"), True
        title = title[:1].upper() + title[1:]
    if item.kind == "video":
        item.needs_reading = item.needs_reading or code or bool(content.WEBINAR.search(item.path.stem)) \
            or names.says_only_who_and_when(item.path.stem, known)
    elif code:  # a hash or one Latin word: what the first page says is the name
        written, in_russian, field = _written_title(item.path)
        if written and (in_russian or names.is_meaningless(names.clean_stem(raw))):
            item.author = author
            if field and author:  # the file's own fields say both
                item.note = note
            else:
                item.note = f"{note or tr('автор не найден')}; {tr('название из первой страницы, проверьте')}"
                item.guess = True
            item.proposed = names.keep_number(item.path.stem, names.build_name("pdf", author, written, item.path.suffix))
            return
        item.needs_reading = names.is_meaningless(names.clean_stem(raw))  # a scan: only a picture
    if russian:
        title = title[:1].upper() + title[1:]  # "Крылова массаж" -> "Крылова. Массаж"
        changed = tr("название из текста файла, проверьте") if how == "text" \
            else tr("название переведено из латиницы, проверьте")
        note = f"{note or tr('автор не найден')}; {changed}"
        item.guess = item.guess or how == "letters"
        if not author:
            item.note, item.guess = note, True
            item.proposed = names.build_name(item.kind, "", title, item.path.suffix)
            return
    if not author:
        item.unclear = names.is_meaningless(names.clean_stem(item.path.stem))
        item.note = tr("ещё не прочитано") if item.needs_reading else tr("автор не найден")
        return
    item.author, item.note = author, note
    if names.doubtful(author, known):
        item.note, item.guess = tr("автор из имени файла, проверьте"), True
    item.proposed = names.build_name(item.kind, author, title, item.path.suffix)


# ---------------- copies get names too

def _says(name: str) -> bool:
    return not names.is_code(Path(name).stem)


def name_copies(removals, items):
    """A copy is a file like any other: it gets a proper name, what to do with it is decided later.
    Of two copies, the one that has no name of its own takes the other's, with a number. Two files
    of one folder are never offered the same name."""
    offered = Counter((i.below, i.proposed.lower()) for i in items if not i.gone)

    def used(name: str, item: Item) -> bool:
        own = item.proposed.lower() == name.lower()
        return offered[item.below, name.lower()] > own or (item.path.parent / name).exists()

    def offer(item: Item, name: str):
        offered[item.below, item.proposed.lower()] -= 1
        item.proposed = name
        offered[item.below, name.lower()] += 1

    def numbered(name: str, item: Item) -> str:
        stem, ext, number = re.sub(r" \(\d+\)$", "", Path(name).stem), item.path.suffix.lower(), 2
        while True:
            candidate = f"{stem} ({number}){ext}"
            if candidate.lower() == item.name.lower():
                return item.name  # it already is the numbered one
            if not used(candidate, item):
                return candidate
            number += 1

    for removal in removals:
        keep, copy = removal.keep, removal.remove
        if not removal.pending or copy.gone or copy.kind == "other" or "typed" in copy.cache:
            continue
        kept_name = keep.name if keep.gone else keep.proposed
        # a copy whose own name says nothing takes the other's name: it is the same book or recording
        if _says(kept_name) and (not _says(copy.proposed) or not _says(copy.name)):
            offer(copy, numbered(kept_name, copy))
        elif _says(copy.proposed) and not _says(kept_name) and not keep.gone and "typed" not in keep.cache:
            offer(keep, copy.proposed)
            offer(copy, numbered(keep.proposed, copy))
            keep.author, keep.note, keep.guess, keep.unclear = copy.author, copy.note, True, False
            continue
        elif copy.proposed.lower() == kept_name.lower() and copy.proposed != copy.name:
            offer(copy, numbered(copy.proposed, copy))
        else:
            continue
        copy.author = names.parse_final(copy.proposed, copy.kind, {}) or keep.author
        copy.guess, copy.unclear, copy.note = True, False, tr("название как у второй копии, проверьте")

    taken = set()
    for item in items:
        if item.gone or item.proposed == item.name or "typed" in item.cache:
            continue
        clash = (item.below, item.proposed.lower()) in taken or (
            item.proposed.lower() != item.name.lower() and (item.path.parent / item.proposed).exists())
        if clash:
            offer(item, numbered(item.proposed, item))
        taken.add((item.below, item.proposed.lower()))
