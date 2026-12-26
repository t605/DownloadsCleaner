import os
import sys
import traceback
from pathlib import Path

APP = "DownloadsCleaner"


def data_dir() -> Path:
    """Settings, state and journals. DOWNLOADS_CLEANER_DATA overrides it (tests)."""
    override = os.environ.get("DOWNLOADS_CLEANER_DATA")
    if override:
        base = Path(override)
    elif os.environ.get("LOCALAPPDATA"):
        base = Path(os.environ["LOCALAPPDATA"]) / APP
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / APP
    base.mkdir(parents=True, exist_ok=True)
    return base


def log_error(text: str = "") -> Path:
    """Adds the current error (or the given text) to log.txt and says where that is."""
    path = data_dir() / "log.txt"
    try:
        with open(path, "a", encoding="utf-8") as stream:
            stream.write((text or traceback.format_exc()) + "\n")
    except OSError:
        pass
    return path


def is_link(path) -> bool:
    """A symbolic link or a Windows junction: what is behind it lives somewhere else."""
    junction = getattr(os.path, "isjunction", None)  # Python 3.12
    if os.path.islink(path) or junction and junction(path):
        return True
    try:
        return getattr(os.lstat(path), "st_reparse_tag", 0) == 0xA0000003  # a junction, for older Python
    except OSError:
        return False


def asset(name: str) -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return root / "assets" / name
