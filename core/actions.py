"""The only place that changes files. Nothing is ever overwritten."""
import os
from pathlib import Path

from .i18n import tr
from . import meta
from .paths import is_link
from .recycle import to_recycle_bin


def taken(source: Path, destination: Path) -> bool:
    if not os.path.lexists(destination):
        return False
    try:  # a change of letter case only is the same file
        return not os.path.samefile(source, destination) or source.parent != destination.parent
    except OSError:
        return True


def rename(item, new_name: str, journal) -> bool:
    """The file stays in its folder: only the name changes."""
    source, destination = item.path, item.path.with_name(new_name)
    was = item.shown
    if Path(new_name).name != new_name or new_name in ("", ".", ".."):
        journal.write("переименование", was, new_name, False, tr("недопустимое имя"))
        return False
    try:
        if taken(source, destination):
            journal.write("переименование", was, new_name, False, tr("имя уже занято"))
            return False
        os.rename(source, destination)
    except OSError as error:
        journal.write("переименование", was, new_name, False, str(error))
        return False
    item.path, item.proposed = destination, destination.name
    journal.write("переименование", was, new_name)
    return True


def unchanged(item) -> bool:
    stat = item.path.stat()
    return stat.st_size == item.size and abs(stat.st_mtime - item.mtime) < 0.01


def same_bytes(removal) -> bool:
    try:
        return meta.md5(removal.remove.path) == meta.md5(removal.keep.path)
    except OSError:
        return False


def remove(removal, journal, trash=to_recycle_bin, proven=None) -> bool:
    """proven: the answer of same_bytes(), when the window has already read the files in the background."""
    item, keep = removal.remove, removal.keep
    try:
        for check in (item, keep):  # nothing may have changed since the table was shown
            if check.gone and not check.moved or not unchanged(check):
                journal.write("удаление копии", item.name, "", False, tr("файлы изменились после сканирования"))
                return False
        if removal.exact and not (same_bytes(removal) if proven is None else proven):
            journal.write("удаление копии", item.name, "", False, tr("файлы изменились после сканирования"))
            return False
        trash(item.path)
    except OSError as error:
        journal.write("удаление копии", item.name, "", False, str(error))
        return False
    item.gone = True
    journal.write("удаление копии", item.name, tr("Корзина"), True, tr("{reason}; остаётся: {name}", reason=removal.reason, name=keep.name))
    return True


def move(planned, root: Path, journal) -> bool:
    source = planned.item.path if planned.item else planned.source
    what = "перемещение" if planned.item else "перемещение папки курса"
    folder = Path(root) / planned.folder
    destination = folder / source.name
    shown = f"{planned.folder}{os.sep}{source.name}"
    try:
        if is_link(folder):
            journal.write(what, source.name, shown, False, tr("это ссылка на другую папку"))
            return False
        folder.mkdir(exist_ok=True)
        if os.path.lexists(destination):
            journal.write(what, source.name, shown, False, tr("в папке уже есть такое имя"))
            return False
        os.rename(source, destination)
    except OSError as error:
        journal.write(what, source.name, shown, False, str(error))
        return False
    if planned.item:
        planned.item.path, planned.item.proposed = destination, destination.name
        planned.item.gone = planned.item.moved = True
    journal.write(what, source.name, shown)
    return True
