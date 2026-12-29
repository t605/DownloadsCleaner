"""Settings and the memory of the last run."""
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from . import i18n
from .paths import data_dir

def default_folder() -> str:
    if sys.platform == "win32":
        return r"D:\Downloads"
    try:  # on Linux Mint the folder may be called "Загрузки"
        found = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        found = ""
    return found or str(Path.home() / "Downloads")


DEFAULTS = {"folder": default_folder(), "disk": "", "exclusions": [], "keep_in_root": [], "language": i18n.DEFAULT,
            "models_declined": False}


_damaged = []
_locked = set()  # files that are there but could not be read: never written over


def is_locked(name: str) -> bool:
    return str(data_dir() / name) in _locked


def _set_aside(path: Path):
    """Keeps a damaged file next to the new one, so that nothing typed in it is lost."""
    aside = path.with_name(path.name + ".bad")
    number = 1
    while os.path.lexists(aside):  # an older damaged copy is kept too
        number += 1
        aside = path.with_name(f"{path.name}.{number}.bad")
    try:
        os.replace(path, aside)
    except OSError:
        _locked.add(str(path))
        return
    _damaged.append(path.name)


def take_damaged() -> list:
    """Names of the files found damaged since the last call."""
    found = list(_damaged)
    _damaged.clear()
    return found


def _read(path: Path, keep=False) -> dict:
    """keep: leave a damaged file where it is (the setup window: the program itself reports it)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))  # Notepad may add a mark at the start
        if not isinstance(data, dict):
            raise ValueError("not a table of settings")
    except FileNotFoundError:
        _locked.discard(str(path))
        return {}
    except OSError:
        _locked.add(str(path))
        return {}
    except ValueError:
        if keep:
            _locked.add(str(path))
        else:
            _locked.discard(str(path))
            _set_aside(path)
        return {}
    _locked.discard(str(path))
    return data


def _write(path: Path, data: dict):
    if str(path) in _locked:
        return
    temporary = path.with_suffix(".new")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(temporary, path)


def load_settings(keep=False) -> dict:
    path = data_dir() / "settings.json"
    data = _read(path, keep)

    def fits(key, value):
        if not isinstance(value, type(DEFAULTS.get(key, value))):
            return False
        return not isinstance(value, list) or all(isinstance(line, str) for line in value)

    good = {key: value for key, value in data.items() if fits(key, value)}
    if len(good) != len(data):
        if keep:
            _locked.add(str(path))
        else:
            _set_aside(path)
    return {**DEFAULTS, **good}


def save_settings(settings: dict):
    _write(data_dir() / "settings.json", settings)


def _key(folder) -> str:
    return os.path.normcase(os.path.abspath(str(folder)))


def last_run(folder):
    """(date text or '', processed files of this folder)."""
    entry = _read(data_dir() / "state.json").get(_key(folder), {})
    return entry.get("last_run", ""), entry.get("processed", {})


def remember(folder, items):
    """Called after a confirmed action: what is in the folder now counts as seen."""
    path = data_dir() / "state.json"
    state = _read(path)
    processed = state.get(_key(folder), {}).get("processed", {})
    for item in items:
        if not item.gone and item.proposed == item.name:  # a new name still waiting is not "seen"
            processed[item.name] = [item.size, int(item.mtime)]
    processed = {name: value for name, value in processed.items() if (Path(folder) / name).exists()}
    state[_key(folder)] = {"last_run": datetime.now().strftime("%d.%m.%Y %H:%M"), "processed": processed}
    _write(path, state)
