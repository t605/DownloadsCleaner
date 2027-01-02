"""What was already found out about a file, kept between runs: reading hundreds of gigabytes again
would take hours. A file is known by its size and time of change, so a new name or folder does not
make it new. Anything deleted as a byte-for-byte copy is still read once more right before."""
import json
import os
import time

from .paths import data_dir

SAVE_EVERY = 30         # seconds: a run that is stopped or cut off keeps what it has done


class Facts:
    def __init__(self):
        self.path = data_dir() / "facts.json"
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}
        if not isinstance(self.data, dict):
            self.data = {}
        self.changed, self.saved = False, time.monotonic()

    @staticmethod
    def of(item) -> str:
        return f"{item.size}:{item.mtime!r}"

    def get(self, key: str, name: str):
        return self.data.get(key, {}).get(name)

    def set(self, key: str, name: str, value):
        self.data.setdefault(key, {})[name] = value
        self.changed = True
        if time.monotonic() - self.saved > SAVE_EVERY:
            self.save()

    def save(self):
        if not self.changed:
            return
        temporary = self.path.with_suffix(".new")
        try:
            temporary.write_text(json.dumps(self.data), encoding="utf-8")
            os.replace(temporary, self.path)
        except OSError:
            return
        self.changed, self.saved = False, time.monotonic()
