"""Preparing the OnKey disk: find what it does not have yet and copy it. Nothing is moved or deleted."""
import hashlib
import os
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from .i18n import tr
from . import cancel, meta
from .paths import is_link
from .scan import TEMP_EXT, excluded, is_hidden

FAT32_LIMIT = 4 * 1024 ** 3 - 1
SKIP_DIRS = {"$recycle.bin", "system volume information", "_rename"}


@dataclass
class CopyTask:
    relative: str
    size: int
    status: str          # copy, present, elsewhere, conflict, too_big, unreadable
    note: str = ""


def walk(root: Path, patterns, unreadable=None, left=None):
    """(relative name, size) of every file to look at. What cannot be read goes to unreadable,
    what the rules leave out goes to left."""
    root = Path(root)

    def relative(path):
        return Path(os.path.relpath(path, root)).as_posix()

    def failed(error):
        if unreadable is not None:
            unreadable.append(relative(error.filename or root))

    def leave(path):
        if left is not None:
            left.append(relative(path))

    for current, directories, _ in os.walk(root, onerror=failed):
        cancel.check()
        kept = []
        for name in sorted(directories):
            path = os.path.join(current, name)
            if name.lower() in SKIP_DIRS or is_link(path):
                continue
            if name.startswith(".") or excluded(name, patterns):
                leave(path)
            else:
                kept.append(name)
        directories[:] = kept
        try:
            with os.scandir(current) as found:
                entries = sorted(found, key=lambda e: e.name.lower())
        except OSError as error:
            failed(error)
            continue
        for entry in entries:
            try:
                if not entry.is_file(follow_symlinks=False) or is_hidden(entry):
                    continue
                suffix = Path(entry.name).suffix.lower()
                if suffix in TEMP_EXT or suffix == ".dcpart":
                    continue
                if excluded(entry.name, patterns):
                    leave(entry.path)
                    continue
                size = entry.stat().st_size
            except OSError:
                if unreadable is not None:
                    unreadable.append(relative(entry.path))
                continue
            yield relative(entry.path), size


def filesystem(path: Path) -> str:
    """NTFS, exFAT, FAT32, ... or '' when unknown."""
    if sys.platform == "win32":
        import ctypes
        volume = ctypes.create_unicode_buffer(260)
        if not ctypes.windll.kernel32.GetVolumePathNameW(str(path), volume, 260):
            return ""
        kind = ctypes.create_unicode_buffer(260)
        ok = ctypes.windll.kernel32.GetVolumeInformationW(volume.value, None, 0, None, None, None, kind, 260)
        return kind.value if ok else ""
    try:
        best, kind = "", ""
        target = Path(path).resolve()
        for line in Path("/proc/mounts").read_text().splitlines():
            _, mount, fstype = line.split()[:3]
            mount = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), mount)  # "\040" is a space
            if (target == Path(mount) or Path(mount) in target.parents) and len(mount) > len(best):
                best, kind = mount, fstype
        return "FAT32" if kind in ("vfat", "msdos") else kind
    except OSError:
        return ""


def check_folders(source: Path, disk: Path) -> str:
    if not source.is_dir():
        return tr("Папка-источник не найдена.")
    if not disk.is_dir():
        return tr("Диск не найден. Подключите его и выберите заново.")
    a, b = source.resolve(), disk.resolve()
    if a == b or a in b.parents or b in a.parents:
        return tr("Папка-источник и диск не должны лежать друг в друге.")
    return ""


def compare(source: Path, disk: Path, patterns, fs=None, progress=None, left=None):
    fs = filesystem(disk) if fs is None else fs
    on_disk = dict(walk(disk, []))
    lower = {name.lower(): name for name in on_disk}
    by_size = {}
    for name, size in on_disk.items():
        by_size.setdefault(size, []).append(name)
    hashes = {}

    def disk_md5(name):
        if name not in hashes:
            hashes[name] = meta.md5(disk / name)
        return hashes[name]

    tasks = []
    unreadable = []
    files = list(walk(source, patterns, unreadable, left))
    for number, (relative, size) in enumerate(files):
        cancel.check()
        if progress:
            progress(tr("Сравниваю: {name}", name=relative), number, len(files))
        existing = lower.get(relative.lower())
        if existing is not None:
            try:  # same name, size and date; with another date the content decides
                same = on_disk[existing] == size and (
                    abs((source / relative).stat().st_mtime - (disk / existing).stat().st_mtime) <= 2
                    or meta.md5(source / relative) == disk_md5(existing))
            except OSError:
                tasks.append(CopyTask(relative, size, "unreadable", tr("не удалось прочитать файл")))
                continue
            if same:
                tasks.append(CopyTask(relative, size, "present"))
            else:
                tasks.append(CopyTask(relative, size, "conflict", tr("на диске другой файл с этим именем")))
            continue
        twin = ""
        if by_size.get(size) and size:
            try:
                mine = meta.md5(source / relative)
                twin = next((name for name in by_size[size] if disk_md5(name) == mine), "")
            except OSError:
                pass  # cannot compare: it is offered for copying, and copying reports the problem
        if twin:
            tasks.append(CopyTask(relative, size, "elsewhere", tr("уже есть на диске: {twin}", twin=twin)))
        elif fs.upper() == "FAT32" and size > FAT32_LIMIT:
            tasks.append(CopyTask(relative, size, "too_big", tr("больше 4 ГБ, на FAT32 не поместится")))
        else:
            tasks.append(CopyTask(relative, size, "copy"))
    tasks += [CopyTask(name, 0, "unreadable", tr("не удалось прочитать файл")) for name in unreadable]
    return tasks, fs


def free_space(disk: Path) -> int:
    return shutil.disk_usage(disk).free


def copy_one(source: Path, disk: Path, task: CopyTask, journal, written=None) -> bool:
    """written(bytes) is told about every block, for the progress bar."""
    origin, destination = source / task.relative, disk / task.relative
    partial = destination.with_name(destination.name + ".dcpart")
    created = False
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        if os.path.lexists(destination):
            journal.write("копирование", task.relative, str(destination), False, tr("имя уже занято"))
            return False
        if partial.is_file() and not is_link(partial):
            partial.unlink()  # left over from our own interrupted copy
        digest = hashlib.md5()
        with open(origin, "rb") as reader, open(partial, "xb") as writer:
            created = True
            for block in iter(lambda: reader.read(1 << 20), b""):
                cancel.check()
                digest.update(block)
                writer.write(block)
                if written:
                    written(len(block))
            writer.flush()
            os.fsync(writer.fileno())
        if meta.md5(partial) != digest.hexdigest():
            raise OSError(tr("копия не совпала с оригиналом"))
        try:
            shutil.copystat(origin, partial)  # the date; some disks refuse it, the content is what matters
        except OSError:
            pass
        if os.path.lexists(destination):
            raise OSError(tr("имя уже занято"))
        os.rename(partial, destination)
    except OSError as error:
        journal.write("копирование", task.relative, str(destination), False, str(error))
        return False
    finally:
        try:
            if created and partial.exists():
                partial.unlink()  # our own unfinished copy: after an error or the Stop button
        except OSError:
            pass  # the disk is gone
    journal.write("копирование", task.relative, str(destination))
    return True
