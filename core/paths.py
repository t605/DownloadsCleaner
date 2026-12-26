import os
import sys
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
        base = Path.home() / ".local" / "share" / APP
    base.mkdir(parents=True, exist_ok=True)
    return base


def asset(name: str) -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return root / "assets" / name
