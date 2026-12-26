"""Where each file goes: the author's folder, several course folders under one surname."""
import os
import re
from dataclasses import dataclass
from pathlib import Path

from . import names
from .scan import NO_AUTHOR_PDF, NO_AUTHOR_VIDEO, SERVICE_DIRS, COURSERA, excluded


@dataclass
class Move:
    source: Path
    folder: str                 # name of the top-level folder it goes into
    item: object = None         # the file Item; None for a course folder
    new_folder: bool = False


def _course_head(name: str) -> str:
    head = re.split(r"\s+[-—–]\s+|(?<=\w\w)\.\s+", name)[0].strip()
    return head if head != name else ""


def _directories(folder: Path, patterns):
    return sorted(e.name for e in os.scandir(folder)
                  if e.is_dir(follow_symlinks=False) and names.norm(e.name) not in SERVICE_DIRS
                  and not COURSERA.search(e.name) and not e.name.startswith((".", "$"))
                  and not excluded(e.name, patterns))


def _main_folder(author: str, directories):
    """The author's existing folder, or ''."""
    surname = names.norm(names.surname_of(author))
    plain = [d for d in directories if not _course_head(d)]
    for wanted in (names.norm(author), surname):
        for directory in plain:
            if names.norm(directory) == wanted:
                return directory
    for directory in plain:
        if names.looks_like_person(directory, {}) and surname in names.norm(directory).split():
            return directory
    return ""


def plan(folder: Path, items, patterns, keep_in_root=(), known=None):
    """Moves of files with a known author, and of course folders when one author has several."""
    folder = Path(folder)
    directories = _directories(folder, patterns)

    def stays(name):
        low = names.norm(name)
        return any(names.norm(p) and names.norm(p) in low for p in keep_in_root)

    courses = {}
    for directory in directories:
        head = _course_head(directory)
        if head and names.looks_like_person(head, known or {}):
            courses.setdefault(names.norm(names.surname_of(head)), []).append((directory, head))

    moves, planned = [], {}

    def target(author):
        existing = _main_folder(author, directories)
        if existing:
            return existing, False
        surname = names.surname_of(author)
        key = names.norm(surname)
        planned.setdefault(key, names.sanitize(surname))
        return planned[key], True

    for key, group in sorted(courses.items()):
        if len(group) < 2 or any(stays(d) for d, _ in group):
            continue
        name, new = target(group[0][1])
        moves += [Move(folder / d, name, None, new) for d, _ in group]

    for item in items:
        if item.gone or item.kind == "other" or not item.author or stays(item.name):
            continue
        name, new = target(item.author)
        if name:
            moves.append(Move(item.path, name, item, new))
    return moves


def plan_no_author(folder: Path, items, kind: str, keep_in_root=()):
    name = NO_AUTHOR_VIDEO if kind == "video" else NO_AUTHOR_PDF
    exists = (Path(folder) / name).is_dir()
    return [Move(i.path, name, i, not exists) for i in items
            if not i.gone and i.kind == kind and not i.author
            and not any(names.norm(p) and names.norm(p) in names.norm(i.name) for p in keep_in_root)]
