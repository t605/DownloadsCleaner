"""Copies. A file is offered for deletion only when the match is proven; the rest goes to the report."""
import re
from dataclasses import dataclass

from .i18n import tr
from . import cancel, meta, names


@dataclass
class Removal:
    remove: object      # Item
    keep: object        # Item
    reason: str
    exact: bool = False     # byte for byte: compared once more right before deleting

    @property
    def pending(self) -> bool:
        """Still to decide: the file is there and so is the one that stays (moving it is fine)."""
        return not self.remove.gone and (not self.keep.gone or self.keep.moved)


QUALITY = re.compile(r"(?i)\b(?:копия|copy|2160p|1440p|1080p|720p|480p|360p|240p|hd|sd)\b")


def plain_stem(item) -> str:
    """The name without quality tags; a "(2)" that stood before "720p" is then at the end."""
    text = QUALITY.sub(" ", names.clean_stem(item.path.stem))
    return " ".join(re.sub(r"[\[(]\s*[\])]", " ", text).split())


def copy_mark(item) -> str:
    """The "(2)" at the end of a name. No mark and "(1)" are what a browser gives a second download."""
    mark = re.search(r"\((\d{1,3})\)$", plain_stem(item))
    return mark.group(1) if mark else "1"


def title_key(item) -> str:
    """Only spaces and ordinary punctuation are ignored: numbers and symbols tell lessons apart."""
    text = re.sub(r"\s*\(\d{1,3}\)$", "", plain_stem(item))
    return " ".join(re.sub(r"[\s._,;!()\[\]\-–—]+", " ", names.norm(text)).split())


def similar_titles(a, b) -> bool:
    """The same title once quality and copy marks are removed. Nothing fuzzy: one letter can be
    another lesson ("left hand" / "right hand", "part I" / "part II")."""
    if copy_mark(a) != copy_mark(b):
        return False
    left, right = title_key(a), title_key(b)
    return bool(left) and left == right


def original_order(item):
    """Smallest first = the file we keep."""
    stem = item.path.stem.lower()
    marked = bool(re.search(r"\(\d{1,2}\)$|копия|\bcopy\b", stem))
    return (marked, names.is_meaningless(item.path.stem), not item.author, item.mtime, len(stem), stem)


def _cached(item, key, function):
    if key not in item.cache:
        try:
            item.cache[key] = function(item.path)
        except OSError:  # busy or unreadable: it is compared with nothing
            item.cache[key] = ""
    return item.cache[key]


def _groups(items, key):
    result = {}
    for item in items:
        value = key(item)
        if value:
            result.setdefault(value, []).append(item)
    return [group for group in result.values() if len(group) > 1]


def find(items, progress=None, filed=()):
    """filed: files in the subfolders; a top-level file identical to one of them is a copy of it.
    Returns (removals, unclear) where unclear is a list of (item, item, why)."""
    live = [i for i in items if not i.gone and i.size > 0]
    removals, unclear, removed = [], [], set()

    def add(group, reason, exact=False):
        group = sorted((i for i in group if id(i) not in removed), key=original_order)
        for other in group[1:]:
            removals.append(Removal(other, group[0], reason, exact))
            removed.add(id(other))

    # 0. byte for byte the same as a file that already lies in a folder
    sizes = {}
    for other in filed:
        if other.size:
            sizes.setdefault(other.size, []).append(other)
    for number, item in enumerate(live):
        cancel.check()
        for other in sizes.get(item.size, ()):
            if progress:
                progress(tr("Сравниваю: {name}", name=item.name), number, len(live))
            mine = _cached(item, "md5", meta.md5)
            if mine and _cached(other, "md5", meta.md5) == mine:
                removals.append(Removal(item, other, tr("полная копия (md5) файла из папки"), True))
                removed.add(id(item))
                break

    # 1. byte for byte (md5 only for files of equal size)
    for number, group in enumerate(_groups([i for i in live if id(i) not in removed], lambda i: i.size)):
        if progress:
            progress(tr("Сравниваю: {name}", name=group[0].name), number, len(live))
        for same in _groups(group, lambda i: _cached(i, "md5", meta.md5)):
            add(same, tr("полная копия (md5)"), exact=True)

    # identical files that both lie in folders inside: they are shown, never offered for deletion
    inside = [i for i in filed if i.below and not i.gone and i.size > 0]
    for group in _groups(inside, lambda i: i.size):
        cancel.check()
        if progress:
            progress(tr("Сравниваю: {name}", name=group[0].name), 0, 0)
        for same in _groups(group, lambda i: _cached(i, "md5", meta.md5)):
            unclear.extend((same[0], other, tr("одинаковые файлы в папках")) for other in same[1:])

    videos = [i for i in live if i.kind == "video" and id(i) not in removed]
    for number, item in enumerate(videos):
        cancel.check()
        if progress:
            progress(tr("Проверяю видео: {name}", name=item.name), number, len(videos))
        _cached(item, "video", meta.video_info)

    # 2. identical picture and sound
    def alike(item):  # only files that could be the same stream are read from start to end
        info = item.cache["video"]
        return (round(info["duration"]), info["width"], info["height"], info["audio"]) if info["duration"] else None

    for group in _groups(videos, alike):
        if progress:
            progress(tr("Сравниваю: {name}", name=group[0].name), 0, 0)
        for same in _groups(group, lambda i: _cached(i, "streams", meta.stream_hash)):
            kinds = {}
            for item in same:  # subtitles are part of what would be lost
                kinds.setdefault(_cached(item, "extras", meta.extras_hash) or id(item), []).append(item)
            for alike_in_all in kinds.values():
                add(alike_in_all, tr("те же видео и звук"))
            first = [members[0] for members in kinds.values()]
            unclear.extend((first[0], other, tr("те же видео и звук, но разные субтитры или вложения"))
                           for other in first[1:])

    # 3. one video in two qualities
    videos = sorted((i for i in videos if id(i) not in removed and i.cache["video"]["duration"]),
                    key=lambda i: i.cache["video"]["duration"])
    for index, a in enumerate(videos):
        for b in videos[index + 1:]:
            cancel.check()
            if b.cache["video"]["duration"] - a.cache["video"]["duration"] > 0.5:
                break
            if id(a) in removed or id(b) in removed:
                continue
            va, vb = a.cache["video"], b.cache["video"]
            pixels_a, pixels_b = va["width"] * va["height"], vb["width"] * vb["height"]
            similar = similar_titles(a, b)
            if not similar:
                # equal length alone proves nothing; report it only for clearly different qualities
                if pixels_a != pixels_b and abs(va["duration"] - vb["duration"]) <= 0.3:
                    unclear.append((a, b, tr("одна длительность, но разные названия")))
                continue
            if pixels_a == pixels_b:
                unclear.append((a, b, tr("похожи, но разрешение одинаковое, а файлы разные")))
                continue
            big, small = (a, b) if a.size > b.size else (b, a)
            vbig, vsmall = big.cache["video"], small.cache["video"]
            if a.size == b.size or vbig["width"] * vbig["height"] < vsmall["width"] * vsmall["height"]:
                unclear.append((a, b, tr("большее разрешение при меньшем размере")))
            elif not vsmall["audio"]:
                unclear.append((a, b, tr("у меньшего файла нет звука")))
            elif vbig["audio"] > vsmall["audio"]:
                unclear.append((a, b, tr("у меньшего файла меньше звуковых дорожек")))
            elif _cached(big, "extras", meta.extras_hash) not in ("none", _cached(small, "extras", meta.extras_hash)):
                unclear.append((a, b, tr("те же видео и звук, но разные субтитры или вложения")))
            elif not _cached(small, "whole", lambda path: meta.complete(path, vsmall["duration"])):
                unclear.append((a, b, tr("файл, который должен остаться, похоже обрывается раньше конца")))
            else:
                removals.append(Removal(big, small, tr("то же видео: остаётся {keep}p, удаляется {remove}p",
                                                  keep=vsmall["height"], remove=vbig["height"])))
                removed.add(id(big))
    return removals, unclear
