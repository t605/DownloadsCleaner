"""Copies. A file is offered for deletion only when the match is proven; the rest goes to the report."""
import difflib
import re
from dataclasses import dataclass

from .i18n import tr
from . import meta, names


@dataclass
class Removal:
    remove: object      # Item
    keep: object        # Item
    reason: str


def title_key(item) -> str:
    text = re.sub(r"\s*\(\d{1,2}\)$", "", names.clean_stem(item.path.stem))
    text = re.sub(r"(?i)\b(?:копия|copy|2160p?|1440p?|1080p?|720p?|480p?|360p?|240p?|hd|sd)\b", " ", text)
    return " ".join(re.findall(r"\w+", names.norm(text)))


def similar_titles(a, b) -> bool:
    marks = [re.search(r"\((\d{1,2})\)$", i.path.stem) for i in (a, b)]
    if all(marks) and marks[0].group(1) != marks[1].group(1):  # "(2)" and "(3)" may be two parts
        return False
    left, right = title_key(a), title_key(b)
    if not left or not right:
        return False
    if re.findall(r"\d+", left) != re.findall(r"\d+", right):  # "часть 1" is not "часть 2"
        return False
    return difflib.SequenceMatcher(None, left, right).ratio() >= 0.85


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


def find(items, progress=None):
    """Returns (removals, unclear) where unclear is a list of (item, item, why)."""
    live = [i for i in items if not i.gone and i.size > 0]
    removals, unclear, removed = [], [], set()

    def add(group, reason):
        group = sorted((i for i in group if id(i) not in removed), key=original_order)
        for other in group[1:]:
            removals.append(Removal(other, group[0], reason))
            removed.add(id(other))

    # 1. byte for byte (md5 only for files of equal size)
    for number, group in enumerate(_groups(live, lambda i: i.size)):
        if progress:
            progress(tr("Сравниваю: {name}", name=group[0].name), number, len(live))
        for same in _groups(group, lambda i: _cached(i, "md5", meta.md5)):
            add(same, tr("полная копия (md5)"))

    videos = [i for i in live if i.kind == "video" and id(i) not in removed]
    for number, item in enumerate(videos):
        if progress:
            progress(tr("Проверяю видео: {name}", name=item.name), number, len(videos))
        _cached(item, "video", meta.video_info)

    # 2. identical picture and sound
    for group in _groups(videos, lambda i: round(i.cache["video"]["duration"]) if i.cache["video"]["duration"] else 0):
        for same in _groups(group, lambda i: _cached(i, "streams", meta.stream_hash)):
            add(same, tr("те же видео и звук"))

    # 3. one video in two qualities
    videos = sorted((i for i in videos if id(i) not in removed and i.cache["video"]["duration"]),
                    key=lambda i: i.cache["video"]["duration"])
    for index, a in enumerate(videos):
        for b in videos[index + 1:]:
            if b.cache["video"]["duration"] - a.cache["video"]["duration"] > 1.0:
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
            else:
                removals.append(Removal(big, small, tr("то же видео: остаётся {keep}p, удаляется {remove}p",
                                                  keep=vsmall["height"], remove=vbig["height"])))
                removed.add(id(big))
    return removals, unclear
