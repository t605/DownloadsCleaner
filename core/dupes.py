"""Copies. A file is offered for deletion only when the match is proven; the rest goes to the report."""
import re
from dataclasses import dataclass

from .i18n import tr
from . import alike, cancel, facts, log, meta, names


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
    """Found out once: kept on the item, and between runs for a file of this size and time."""
    if key not in item.cache:
        known = item.cache.get("facts")
        value = known.get(known.of(item), key) if known else None
        if value is None:
            try:
                value = function(item.path)
            except Exception:  # busy, unreadable or broken: it is compared with nothing
                log.error(f"{key} of {item.shown}")
                value = ""
            if known and value not in ("", None) and not (key == "video" and not value["duration"]):
                known.set(known.of(item), key, value)
        item.cache[key] = value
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
    known = facts.Facts()
    for item in list(items) + list(filed):
        item.cache["facts"] = known
    try:
        return _find(items, progress, filed, known)
    finally:  # also when it is stopped: the next run goes on from here
        known.save()


def _find(items, progress, filed, known):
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
    within = [i for i in filed if i.below and i.kind == "video" and not i.gone and i.size > 0]
    for number, item in enumerate(videos + within):
        cancel.check()
        if progress:
            progress(tr("Проверяю видео: {name}", name=item.name), number, len(videos) + len(within))
        _cached(item, "video", meta.video_info)

    # 2. identical picture and sound
    def alike(item):  # only files that could be the same stream are read from start to end
        info = item.cache["video"]
        return (round(info["duration"]), info["width"], info["height"], info["audio"]) if info["duration"] else None

    def near_in_size(group):  # other labels in the file change its size very little
        sizes = sorted(i.size for i in group)
        return [i for i in group if sum(abs(i.size - s) <= max(1 << 20, s // 50) for s in sizes) > 1]

    for group in map(near_in_size, _groups(videos, alike)):
        if not group:  # one length and size of picture, but no two files close enough in size
            continue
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

    _recordings(videos + within, removed, removals, unclear, progress, known)
    return removals, unclear


SAME_LENGTH = 1.5       # seconds: only such videos can be one recording


def _in_the_way(goes, stays) -> str:
    """Why the file that would stay cannot replace the other one; '' when it can."""
    vgoes, vstays = goes.cache["video"], stays.cache["video"]
    if vgoes["audio"] and not vstays["audio"]:
        return tr("у меньшего файла нет звука")
    if vgoes["audio"] > vstays["audio"]:
        return tr("у меньшего файла меньше звуковых дорожек")
    if _cached(goes, "extras", meta.extras_hash) not in ("none", _cached(stays, "extras", meta.extras_hash)):
        return tr("те же видео и звук, но разные субтитры или вложения")
    if not _cached(stays, "whole", lambda path: meta.complete(path, vstays["duration"])):
        return tr("файл, который должен остаться, похоже обрывается раньше конца")
    return ""


def _verdict(a, b, known, heard) -> str:
    """alike.verdict, remembered for this pair of files between runs."""
    pair = "~".join(sorted((known.of(a), known.of(b))))
    found = known.get(pair, "verdict")
    if found is None:
        try:
            found = alike.verdict(a, b, heard)
        except Exception:  # nothing is proven and nothing is remembered: next time it is tried again
            log.error(f"comparing {a.shown} and {b.shown}")
            return "unsure"
        log.write(f"compared: {a.shown} | {b.shown} | {found}")
        known.set(pair, "verdict", found)
    return found


def _recordings(videos, removed, removals, unclear, progress, known):
    """3. One recording saved twice: in two qualities, under two names, or encoded again. Of equal length
    and different data, so the sound and the pictures themselves are compared. The smaller file stays.
    A file in a folder is never deleted; a top-level copy of it may be."""
    videos = sorted((i for i in videos if id(i) not in removed and i.cache["video"]["duration"]),
                    key=lambda i: i.cache["video"]["duration"])
    kept, heard = set(), {}
    for index, a in enumerate(videos):
        for b in videos[index + 1:]:
            cancel.check()
            gap = b.cache["video"]["duration"] - a.cache["video"]["duration"]
            if gap > SAME_LENGTH:
                break
            if id(a) in removed or id(b) in removed:
                continue
            va, vb = a.cache["video"], b.cache["video"]
            pixels_a, pixels_b = va["width"] * va["height"], vb["width"] * vb["height"]
            similar = similar_titles(a, b)
            if progress:
                progress(tr("Сверяю записи: {name}", name=a.name), index, len(videos))
            found = _verdict(a, b, known, heard)
            if a.below or b.below:
                _with_folders(a, b, found, similar, removed, removals, unclear)
                continue
            # the same title in two qualities is one recording unless the content says otherwise
            two_qualities = similar and pixels_a != pixels_b and gap <= 0.5 and found != "different"
            if found != "same" and not two_qualities:
                if similar or (pixels_a != pixels_b and gap <= 0.3):
                    unclear.append((a, b, tr("разные записи: звук или кадры не совпадают") if found == "different"
                                    else tr("не удалось проверить, одна ли это запись")))
                continue
            stays, goes = sorted((a, b), key=lambda i: (i.size, original_order(i)))
            if abs(a.size - b.size) <= 0.03 * max(a.size, b.size) and pixels_a == pixels_b:
                stays, goes = sorted((a, b), key=original_order)  # no difference in quality: the better name
            if id(goes) in kept:
                stays, goes = goes, stays
            vstays, vgoes = stays.cache["video"], goes.cache["video"]
            smaller = vstays["width"] * vstays["height"]
            bigger = vgoes["width"] * vgoes["height"]
            if two_qualities and found != "same" and (a.size == b.size or bigger < smaller):
                unclear.append((a, b, tr("большее разрешение при меньшем размере")))
                continue
            problem = tr("не удалось проверить, одна ли это запись") if id(goes) in kept else _in_the_way(goes, stays)
            if problem:
                unclear.append((a, b, problem))
                continue
            if found != "same":
                reason = tr("то же видео: остаётся {keep}p, удаляется {remove}p",
                            keep=vstays["height"], remove=vgoes["height"])
            elif bigger > smaller:
                reason = tr("та же запись (сверены только 8 отрывков): у удаляемой качество выше, {remove}p против {keep}p",
                            keep=vstays["height"], remove=vgoes["height"])
            elif bigger < smaller:
                reason = tr("та же запись (сверены только 8 отрывков): остаётся меньший файл с лучшим качеством")
            elif goes.size > stays.size * 1.03:
                reason = tr("та же запись (сверены только 8 отрывков): удаляется больший файл того же разрешения")
            else:
                reason = tr("та же запись (сверены только 8 отрывков), качество одинаковое")
            removals.append(Removal(goes, stays, reason))
            removed.add(id(goes))
            kept.add(id(stays))


def _with_folders(a, b, found, similar, removed, removals, unclear):
    if found != "same":
        if similar:
            unclear.append((a, b, tr("разные записи: звук или кадры не совпадают") if found == "different"
                            else tr("не удалось проверить, одна ли это запись")))
        return
    if a.below and b.below:
        unclear.append((a, b, tr("та же запись; файлы в папках программа не удаляет")))
        return
    goes, stays = (b, a) if a.below else (a, b)
    problem = _in_the_way(goes, stays)
    if problem:
        unclear.append((goes, stays, problem))
        return
    removals.append(Removal(goes, stays, tr("та же запись, что и файл из папки (сверены только 8 отрывков)")))
    removed.add(id(goes))
