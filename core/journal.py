"""One text file per run: time, what was done, what was before and after, the result."""
from datetime import datetime

from . import log
from .i18n import tr
from .paths import data_dir


class Journal:
    def __init__(self):
        folder = data_dir() / "logs"
        self.results, self.error = [], ""
        try:
            folder.mkdir(exist_ok=True)
        except OSError as error:
            self.error = str(error)
        self.path = folder / f"log-{datetime.now():%Y-%m-%d_%H-%M-%S}.txt"

    def write(self, action: str, was: str, now: str = "", ok: bool = True, reason: str = ""):
        self.results.append((action, was, now, ok, reason))
        line = " | ".join([f"{datetime.now():%d.%m.%Y %H:%M:%S}", tr(action), was, now,
                           tr("сделано") if ok else tr("пропущено"), reason])
        log.write(f"action: {line}")
        try:
            with open(self.path, "a", encoding="utf-8-sig" if not self.path.exists() else "utf-8") as stream:
                stream.write(line + "\n")
        except OSError as error:  # a full disk must not stop the work half way
            self.error = str(error)

    def count(self, *actions) -> int:
        return sum(1 for a, _, _, ok, _ in self.results if ok and a in actions)

    def skipped(self):
        return [r for r in self.results if not r[3]]
