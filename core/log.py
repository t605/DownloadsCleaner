"""One file per run with everything the program did, to find out later what went wrong. It holds names
of the person's files, stays on this computer and is never sent anywhere."""
import faulthandler
import os
import platform
import sys
import threading
import traceback
from datetime import datetime
from pathlib import Path

from .paths import data_dir
from .version import VERSION

_lock = threading.RLock()
_path = None
_crashes = None     # kept open: a crash inside a video library writes here by itself


def path() -> Path:
    """The file of this run, made when first asked for."""
    global _path
    with _lock:
        folder = data_dir() / "logs"
        if _path is None or _path.parent != folder:
            try:
                folder.mkdir(exist_ok=True)
            except OSError:
                pass
            _path = folder / f"run-{datetime.now():%Y-%m-%d_%H-%M-%S}-{os.getpid()}.txt"
            write(f"Downloads Cleaner {VERSION} | Python {platform.python_version()} | {platform.platform()} | "
                  f"{'installed' if getattr(sys, 'frozen', False) else 'from source'}")
        return _path


def write(text: str):
    with _lock:
        target = path()
        try:
            new = not target.exists()
            with open(target, "a", encoding="utf-8-sig" if new else "utf-8", errors="replace") as stream:
                stream.write(f"{datetime.now():%d.%m.%Y %H:%M:%S} {text}\n")
        except OSError:     # a full disk must not stop the work
            pass


def error(what: str, trace: str = ""):
    """The current error, or the given one, with every line of where it happened."""
    write(f"ERROR {what}\n{(trace or traceback.format_exc()).rstrip()}")


def watch_crashes():
    global _crashes
    try:
        _crashes = open(path(), "a", encoding="utf-8")
        faulthandler.enable(_crashes)
    except (OSError, ValueError, RuntimeError):
        pass
