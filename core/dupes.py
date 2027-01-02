"""Copies. A file is offered for deletion only when the match is proven; the rest goes to the report.
Proven means: the same bytes, the same video and sound packets, or the whole recording compared."""
import re
from dataclasses import dataclass
from pathlib import Path

from .i18n import tr
from . import alike, cancel, compare, facts, log, meta, names


@dataclass
class Removal:
    remove: object      # Item
    keep: object        # Item
    reason: str
    exact: bool = False     # byte for byte: compared once more right before deleting
    how: str = ""           # how the match was proven
    places: tuple = ()      # where they differ: (what, from, to, from in the file that stays), in seconds
    takes: object = None    # where the file that stays goes afterwards: the better name and place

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


def find(items, progress=None, filed=(), later=None):
    """filed: files in the subfolders. Returns (removals, unclear) where unclear is a list of
    (item, item, why). later: a list that receives the pairs that still have to be read whole (see verify);
    without it they are read at once."""
    known = facts.Facts()
    for item in list(items) + list(filed):
        item.cache["facts"] = known
    try:
        return _find(items, progress, filed, known, later)
    finally:  # also when it is stopped: the next run goes on from here
        known.save()


def _find(items, progress, filed, known, later):
    live = [i for i in items if not i.gone and i.size > 0]
    removals, unclear, removed, kept = [], [], set(), set()

    def add(group, reason, how, exact=False):
        group = sorted((i for i in group if id(i) not in removed), key=lambda i: (id(i) not in kept,
                                                                                original_order(i)))
        for other in group[1:]:
            removals.append(Removal(other, group[0], reason, exact, how))
            removed.add(id(other))
            kept.add(id(group[0]))

    same_bytes = tr("байт в байт (md5)")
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
                removals.append(Removal(item, other, tr("полная копия (md5) файла из папки"), True, same_bytes))
                removed.add(id(item))
                kept.add(id(other))
                break

    # 1. byte for byte (md5 only for files of equal size)
    for number, group in enumerate(_groups([i for i in live if id(i) not in removed], lambda i: i.size)):
        cancel.check()
        if progress:
            progress(tr("Сравниваю: {name}", name=group[0].name), number, len(live))
        for same in _groups(group, lambda i: _cached(i, "md5", meta.md5)):
            add(same, tr("полная копия (md5)"), same_bytes, exact=True)

    # identical files that both lie in folders inside (not the ones the rules leave alone)
    inside = [i for i in filed if i.below and not i.gone and i.size > 0]
    for group in _groups(inside, lambda i: i.size):
        cancel.check()
        if progress:
            progress(tr("Сравниваю: {name}", name=group[0].name), 0, 0)
        for same in _groups(group, lambda i: _cached(i, "md5", meta.md5)):
            add(same, tr("полная копия (md5)"), same_bytes, exact=True)

    videos = [i for i in live if i.kind == "video" and id(i) not in removed]
    videos += [i for i in inside if i.kind == "video" and id(i) not in removed]
    for number, item in enumerate(videos):
        cancel.check()
        if progress:
            progress(tr("Проверяю видео: {name}", name=item.name), number, len(videos))
        _cached(item, "video", meta.video_info)

    # 2. identical picture and sound
    def identical(item):  # only files that could be the same stream are read from start to end
        info = item.cache["video"]
        return (round(info["duration"]), info["width"], info["height"], info["audio"]) if info["duration"] else None

    def near_in_size(group):  # other labels in the file change its size very little
        sizes = sorted(i.size for i in group)
        return [i for i in group if sum(abs(i.size - s) <= max(1 << 20, s // 50) for s in sizes) > 1]

    for group in map(near_in_size, _groups(videos, identical)):
        if not group:  # one length and size of picture, but no two files close enough in size
            continue
        if progress:
            progress(tr("Сравниваю: {name}", name=group[0].name), 0, 0)
        for same in _groups(group, lambda i: _cached(i, "streams", meta.stream_hash)):
            kinds = {}
            for item in same:  # subtitles are part of what would be lost
                kinds.setdefault(_cached(item, "extras", meta.extras_hash) or id(item), []).append(item)
            for alike_in_all in kinds.values():
                add(alike_in_all, tr("те же видео и звук"), tr("видео и звук совпадают пакет в пакет"))
            first = [members[0] for members in kinds.values()]
            unclear.extend((first[0], other, tr("те же видео и звук, но разные субтитры или вложения"))
                           for other in first[1:])

    # 3. one recording saved twice: these pairs are read whole
    pairs = _candidates([i for i in videos if id(i) not in removed], unclear, progress, known)
    if later is None:
        check_pairs(pairs, removals, unclear, progress, known)
    else:
        later.extend(pairs)
    assign_takes(removals)
    return removals, unclear


SAME_LENGTH = 1.5       # seconds: videos of one length
HEADS_ALIKE = 0.9


def _candidates(videos, unclear, progress, known):
    """The pairs worth reading whole: of one length, and not plainly different; or of different length
    with one title or the same sound at one place (a copy that was cut off)."""
    videos = sorted((i for i in videos if i.cache["video"]["duration"]),
                    key=lambda i: i.cache["video"]["duration"])
    pairs, equal = [], set()
    for index, a in enumerate(videos):
        for b in videos[index + 1:]:
            cancel.check()
            gap = b.cache["video"]["duration"] - a.cache["video"]["duration"]
            if gap > SAME_LENGTH:
                break
            if progress:
                progress(tr("Сверяю записи: {name}", name=a.name), index, len(videos))
            equal.add((id(a), id(b)))
            if _screen(a, b, known):
                pairs.append((a, b))
            elif _worth_saying(a, b):
                unclear.append((a, b, tr("разные записи: звук или кадры не совпадают")))

    longer = _same_heads(videos, progress)
    for index, a in enumerate(videos):
        for b in videos[index + 1:]:
            if (id(a), id(b)) in equal or b.cache["video"]["duration"] - a.cache["video"]["duration"] <= SAME_LENGTH:
                continue
            if similar_titles(a, b) or (id(a), id(b)) in longer:
                pairs.append((a, b))
    return pairs


def _same_heads(videos, progress):
    """{(id of the shorter, id of the longer)}: the pairs that sound alike at one fixed place."""
    import numpy
    heads, owners = [], []
    for number, item in enumerate(videos):
        cancel.check()
        info = item.cache["video"]
        if not info["audio"] or info["duration"] < compare.HEAD_AT + compare.HEAD:
            continue
        if progress:
            progress(tr("Ищу обрезанные копии: {name}", name=item.name), number, len(videos))
        found = _cached(item, "head", compare.head)
        if found:
            heads.append(found)
            owners.append(item)
    if len(heads) < 2:
        return set()
    sound = numpy.array(heads, dtype="float64")
    length, slack = sound.shape[1], 40  # four seconds either way

    def rows(part):
        part = part - part.mean(axis=1, keepdims=True)
        scale = numpy.linalg.norm(part, axis=1, keepdims=True)
        return numpy.divide(part, scale, out=numpy.zeros_like(part), where=scale > 1e-9)

    middle = rows(sound[:, slack:length - slack])
    best = numpy.zeros((len(heads), len(heads)))
    for shift in range(2 * slack + 1):
        cancel.check()
        best = numpy.maximum(best, middle @ rows(sound[:, shift:shift + length - 2 * slack]).T)
    best = numpy.maximum(best, best.T)
    return {(id(owners[i]), id(owners[j])) for i, j in zip(*numpy.nonzero(best >= HEADS_ALIKE)) if i < j}


def _screen(a, b, known) -> bool:
    """alike.could_be_one, remembered for this pair of files between runs."""
    pair = "~".join(sorted((known.of(a), known.of(b))))
    found = known.get(pair, "screen")
    if found is None:
        try:
            found = alike.could_be_one(a, b)
        except Exception:  # nothing is proven: the whole comparison decides
            log.error(f"looking at {a.shown} and {b.shown}")
            return True
        known.set(pair, "screen", found)
    return found


def _pixels(item) -> int:
    return item.cache["video"]["width"] * item.cache["video"]["height"]


def _worth_saying(a, b) -> bool:
    """Do two files that are not one recording look as if the person could think they are?"""
    gap = abs(b.cache["video"]["duration"] - a.cache["video"]["duration"])
    return similar_titles(a, b) or (_pixels(a) != _pixels(b) and gap <= 0.3)


DAY = re.compile(r"(?i)(?:день|day)\W{0,3}(\d{1,2})|(?<!\d)(\d{1,2})\W{0,3}(?:й\W{1,3})?(?:день|day)")


def _day(item) -> str:
    found = DAY.search(item.path.stem)
    return (found.group(1) or found.group(2)) if found else ""


def _whole(goes, stays, known, sounds, progress):
    """compare.compare, remembered: reading two long recordings takes minutes."""
    pair = f"{known.of(goes)}>{known.of(stays)}"
    found = known.get(pair, "whole2")
    if found is not None:
        return compare.Result(*found)
    try:
        result = compare.compare(goes, stays, sounds, progress)
    except Exception:  # nothing is proven and nothing is remembered: next time it is tried again
        log.error(f"comparing {goes.shown} and {stays.shown}")
        return compare.Result("unsure")
    log.write(f"compared whole: {goes.shown} | {stays.shown} | {result.status} | {result.places}")
    known.set(pair, "whole2", result.as_list())
    return result


def verify(pairs, removals, unclear, progress=None):
    """The second, long step: the candidate pairs are read whole. Adds to removals and unclear; each pair
    is taken off the list once it is decided, so that a stopped run knows what is left."""
    known = facts.Facts()
    for a, b in pairs:
        a.cache["facts"] = b.cache["facts"] = known
    try:
        check_pairs(pairs, removals, unclear, progress, known)
    finally:
        known.save()
        assign_takes(removals)


def check_pairs(pairs, removals, unclear, progress, known):
    """The smaller file stays, when it is complete and everything in the other one is in it."""
    removed, kept = {id(r.remove) for r in removals}, {id(r.keep) for r in removals}
    sounds, total, number = {}, len(pairs), 0
    while pairs:
        a, b = pairs[0]
        cancel.check()
        number += 1
        if id(a) not in removed and id(b) not in removed:
            _check(a, b, removals, unclear, removed, kept, known, sounds, progress, number, total)
        pairs.pop(0)


def _check(a, b, removals, unclear, removed, kept, known, sounds, progress, number, total):
    gap = abs(b.cache["video"]["duration"] - a.cache["video"]["duration"])
    cut = gap > SAME_LENGTH
    if cut:
        goes, stays = sorted((a, b), key=lambda i: i.cache["video"]["duration"])
    else:
        stays, goes = sorted((a, b), key=lambda i: (i.size, original_order(i)))
        if id(goes) in kept:
            stays, goes = goes, stays
    problem = _in_the_way(goes, stays)
    incomplete = tr("файл, который должен остаться, похоже обрывается раньше конца")
    swapped = False
    if problem == incomplete and not cut and id(stays) not in kept and not _in_the_way(stays, goes):
        stays, goes, problem, swapped = goes, stays, "", True
    if problem:
        unclear.append((goes, stays, problem))
        return

    def step(percent, stage):
        stages = {1: tr("звук первого файла"), 2: tr("звук второго файла"), 3: tr("кадры")}
        progress(tr("Сверяю целиком: {name}: {what} {percent}%", name=goes.name, what=stages[stage],
                    percent=percent), number - 1, total)

    if progress:
        progress(tr("Сверяю целиком: {name}", name=goes.name), number - 1, total)
    result = _whole(goes, stays, known, sounds, progress and step)
    if result.status in ("other", "unsure"):
        if similar_titles(a, b) or (not cut and _worth_saying(a, b)):
            unclear.append((a, b, tr("разные записи: звук или кадры не совпадают") if result.status == "other"
                            else tr("не удалось проверить, одна ли это запись")))
        return
    if id(goes) in kept:  # both already stay for other copies: one step at a time
        unclear.append((a, b, tr("похоже на одну запись: сверится снова после удаления других копий")))
        return
    vstays, vgoes = stays.cache["video"], goes.cache["video"]
    smaller, bigger = _pixels(stays), _pixels(goes)
    if cut:
        reason = tr("обрезанная копия: оставляемый файл длиннее на {extra}", extra=compare.clock(gap))
    elif swapped:
        reason = tr("меньший файл обрывается раньше конца: остаётся полный")
    elif result.status == "differs":
        reason = tr("почти та же запись: есть отличия, посмотрите их до удаления")
    elif bigger > smaller:
        reason = tr("та же запись: у удаляемой качество выше, {remove}p против {keep}p",
                    keep=vstays["height"], remove=vgoes["height"])
    elif bigger < smaller:
        reason = tr("та же запись: остаётся меньший файл с лучшим качеством")
    elif goes.size > stays.size * 1.03:
        reason = tr("та же запись: удаляется больший файл того же разрешения")
    else:
        reason = tr("та же запись, качество одинаковое")
    how = tr("весь звук и кадр каждую минуту")
    if _day(goes) and _day(stays) and _day(goes) != _day(stays):
        how += "; " + tr("номер дня в названиях разный, сверено по содержимому")
    places = tuple(tuple(place) for place in result.places)
    removals.append(Removal(goes, stays, reason, False, how, places))
    removed.add(id(goes))
    kept.add(id(stays))


def differs(removal) -> str:
    """Where the two differ, in words: "sound 12:00-15:30". The times are those of the file that goes."""
    words = {"sound": tr("звук"), "picture": tr("кадры")}
    return "; ".join(f"{words[what]} {compare.clock(low)}–{compare.clock(high)}"
                     for what, low, high, _ in removal.places)


def _name_score(item):
    stem = item.path.stem
    marked = bool(re.search(r"\(\d{1,2}\)$|копия|\bcopy\b", stem.lower()))
    return (not names.is_meaningless(stem), not marked, bool(item.author))


def _tidy_stem(item) -> str:
    """The name the program offers for this file, when it is sure of it; else the name as it is."""
    if item.proposed and item.proposed != item.name and not item.guess:
        return re.sub(r" \(\d+\)$", "", Path(item.proposed).stem)
    return item.path.stem


def _own_folder(item) -> bool:
    """It lies in a folder that means something, not in one of the sorting folders."""
    from .scan import SERVICE_DIRS
    folder = item.path.parent.name
    return bool(item.below) and not folder.startswith("_") and names.norm(folder) not in SERVICE_DIRS


def assign_takes(removals):
    """Of two copies the smaller one stays. Where the one that goes has the better name or lies in the
    better place, the one that stays takes them over, once the other is gone."""
    groups = {}
    for removal in removals:
        removal.takes = None
        groups.setdefault(id(removal.keep), []).append(removal)
    for group in groups.values():
        keep = group[0].keep
        if keep.gone:
            continue
        best = max(group, key=lambda r: (_name_score(r.remove), _own_folder(r.remove)))
        goes = best.remove
        better = _name_score(goes) > _name_score(keep)
        folder = goes.path.parent if _own_folder(goes) and (better or not _own_folder(keep)) else keep.path.parent
        stem = _tidy_stem(goes) if better else keep.path.stem
        target = folder / (names.one_dot(stem) + keep.path.suffix)
        if target != keep.path:
            best.takes = target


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
