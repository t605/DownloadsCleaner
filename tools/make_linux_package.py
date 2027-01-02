"""Makes dist/DownloadsCleaner-<version>-Linux.tar.gz (sources, run.sh and a .deb installer). Runs on Windows too.

    python tools/make_linux_package.py
"""
import gzip
import io
import struct
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.version import VERSION  # noqa: E402

TOP = "DownloadsCleaner-Linux"
DEPENDS = ("python3 (>= 3.10), python3-venv, libxcb-cursor0, libxcb-icccm4, libxcb-keysyms1, libxcb-image0, "
           "libxcb-render-util0, libxcb-shape0, libxcb-xkb1, libxkbcommon-x11-0, libegl1, libgl1, zenity, xdg-user-dirs")


def text(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def program_files() -> dict:
    """relative name -> (content, mode)"""
    files = {"run.sh": (text(ROOT / "linux" / "run.sh"), 0o755)}
    for name in ("main.py", "requirements.txt", "README.txt", "LICENSE", "THIRD-PARTY-NOTICES.txt",
                 "licenses/GPL-3.0.txt", "licenses/LGPL-3.0.txt"):
        files[name] = (text(ROOT / name), 0o644)
    files["assets/logo.ico"] = ((ROOT / "assets" / "logo.ico").read_bytes(), 0o644)  # the owner's logo, unchanged
    files["assets/app.ico"] = ((ROOT / "assets" / "app.ico").read_bytes(), 0o644)
    for folder in ("core", "ui"):
        for path in sorted((ROOT / folder).glob("*.py")):
            files[f"{folder}/{path.name}"] = (text(path), 0o644)
    return files


def png_from_ico(data: bytes):
    """The largest PNG picture stored inside the .ico, byte for byte."""
    count = struct.unpack_from("<H", data, 4)[0]
    best = None
    for index in range(count):
        width, _, _, _, _, _, size, offset = struct.unpack_from("<BBBBHHII", data, 6 + 16 * index)
        picture = data[offset:offset + size]
        if picture.startswith(b"\x89PNG") and (best is None or (width or 256) > best[0]):
            best = (width or 256, picture)
    return best


def tar_gz(files: dict) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.GNU_FORMAT) as archive:
        folders = set()
        for name, (content, mode) in sorted(files.items()):
            parts = name.split("/")
            for depth in range(1, len(parts)):
                folder = "/".join(parts[:depth])
                if folder not in folders and folder != ".":
                    folders.add(folder)
                    entry = tarfile.TarInfo(folder)
                    entry.type, entry.mode = tarfile.DIRTYPE, 0o755
                    archive.addfile(entry)
            entry = tarfile.TarInfo(name)
            entry.size, entry.mode = len(content), mode
            archive.addfile(entry, io.BytesIO(content))
    return gzip.compress(buffer.getvalue(), mtime=0)


def ar(members) -> bytes:
    result = b"!<arch>\n"
    for name, content in members:
        result += f"{name:<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(content):<10}`\n".encode("ascii") + content
        if len(content) % 2:
            result += b"\n"
    return result


def deb(files: dict) -> bytes:
    data = {f"./opt/downloadscleaner/{name}": value for name, value in files.items()}
    data["./usr/bin/downloadscleaner"] = (b'#!/bin/sh\nexec bash /opt/downloadscleaner/run.sh "$@"\n', 0o755)
    size, icon = png_from_ico(files["assets/app.ico"][0])
    data[f"./usr/share/icons/hicolor/{size}x{size}/apps/downloadscleaner.png"] = (icon, 0o644)
    data["./usr/share/applications/downloadscleaner.desktop"] = ((
        "[Desktop Entry]\nType=Application\nName=Downloads Cleaner\nName[ru]=Очистка загрузок\n"
        "Name[he]=ניקוי הורדות\nExec=downloadscleaner\n"
        "Icon=downloadscleaner\nTerminal=false\nCategories=Utility;\nStartupWMClass=downloadscleaner\n"
    ).encode("utf-8"), 0o644)
    control = (f"Package: downloadscleaner\nVersion: {VERSION}\nSection: utils\nPriority: optional\n"
               f"Architecture: all\nDepends: {DEPENDS}\nMaintainer: Michael\n"
               "Description: DownloadsCleaner - tidies a downloads folder\n"
               " Renames, finds copies and sorts by author only after confirmation.\n"
               " The Python libraries are downloaded on the first start. Built with Claude Code.\n")
    return ar([("debian-binary", b"2.0\n"), ("control.tar.gz", tar_gz({"./control": (control.encode(), 0o644)})),
               ("data.tar.gz", tar_gz(data))])


def main():
    files = program_files()
    package = {f"{TOP}/{name}": value for name, value in files.items()}
    package[f"{TOP}/DownloadsCleaner-Setup.deb"] = (deb(files), 0o644)
    out = ROOT / "dist" / f"DownloadsCleaner-{VERSION}-Linux.tar.gz"
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(tar_gz(package))
    print(out)


if __name__ == "__main__":
    main()
