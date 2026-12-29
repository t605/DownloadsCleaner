"""The top level of the folder: which files we look at, which we leave alone, which are new."""
import fnmatch
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from .i18n import tr
from . import cancel, meta, names, translit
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
    unclear: bool = False           # the name says nothing: no new name is offered, the person types it
    heard: str = ""                 # what was read from the video itself
    seen: bool = False              # the video itself has been read
    gone: bool = False              # deleted or moved away
    moved: bool = False             # gone from the top level, but still on the disk at .path
    cache: dict = field(default_factory=dict)

    @property
    def name(self) -> str:
        return self.path.name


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


def scan(folder: Path, patterns, processed: dict, progress=None):
    """Returns (items, skipped names, known authors)."""
    folder = Path(folder)
    known = author_folders(folder, patterns)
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


def _russian_stem(item: Item):
    """(the file name in Russian, where it came from) for a name typed in Latin letters."""
    stem = names.clean_stem(item.path.stem)
    if not translit.is_latin(stem) or names.is_meaningless(stem) and "_" not in item.path.stem:
        return "", ""
    inside = ""
    if item.kind == "pdf":
        info = meta.pdf_info(item.path)
        inside = info["title"] + "\n" + info["text"]
    russian, how = translit.russian_title(stem, inside)
    return ("", "") if names.is_meaningless(russian) else (russian, how)


def propose(item: Item, known: dict):
    item.proposed, item.author, item.note, item.guess = item.name, "", "", False
    item.unclear = False
    if item.kind == "other":
        return
    russian, how = _russian_stem(item)  # "aptechka" -> "Аптечка"
    stem = russian or item.path.stem
    if item.kind == "pdf":
        author, title, note, item.guess = meta.pdf_author_title(item.path, known, stem)
    else:
        author, title = names.split_author_title(stem, "video", known)
        note = tr("из имени файла") if author else ""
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
        item.unclear = item.kind == "video" and names.is_meaningless(names.clean_stem(item.path.stem))
        item.note = tr("имя непонятное, впишите сами") if item.unclear else tr("автор не найден")
        return
    item.author, item.note = author, note
    if names.doubtful(author, known):
        item.note, item.guess = tr("автор из имени файла, проверьте"), True
    item.proposed = names.build_name(item.kind, author, title, item.path.suffix)
