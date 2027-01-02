"""Are two videos one recording? Their sound and pictures are compared at several places; equal length
or a similar name proves nothing."""
from . import cancel, log, meta

PLACES = (0.07, 0.19, 0.31, 0.43, 0.55, 0.67, 0.79, 0.91)
SECONDS = 5             # of sound compared at each place
SLACK = 1               # seconds one copy may start later than the other
RATE = 8000
STEP = RATE // 10       # loudness is measured ten times a second
SIZE = (64, 36)


def _start(stream) -> float:
    return float(stream.start_time * stream.time_base) if stream.start_time else 0.0


def picture(path, moment: float):
    """The picture shown at this moment, small and grey; None when there is none."""
    import numpy
    try:
        with meta.open_media(path) as container:
            if not container.streams.video:
                return None
            stream = container.streams.video[0]
            wanted = _start(stream) + moment
            container.seek(int(wanted / stream.time_base), stream=stream)  # the key frame before
            shown = None
            for number, frame in enumerate(container.decode(stream)):
                cancel.check()
                shown = frame
                if frame.time is None or frame.time >= wanted - 0.001 or number > 900:
                    break
            if shown is None:
                return None
            small = shown.reformat(width=SIZE[0], height=SIZE[1], format="gray", interpolation="AREA")
            plane = small.planes[0]
            rows = numpy.frombuffer(bytes(plane), dtype=numpy.uint8).reshape(SIZE[1], plane.line_size)
            return rows[:, :SIZE[0]].astype("int16")
    except Exception:
        log.error(f"picture at {moment} s of {path}")
        return None


def loudness(path, start: float, seconds: float):
    """How loud it is, ten times a second, from start on; None when there is no sound."""
    import av
    import numpy
    try:
        with meta.open_media(path) as container:
            if not container.streams.audio:
                return None
            stream = container.streams.audio[0]
            wanted = _start(stream) + start
            if start > 0:
                container.seek(int(wanted / stream.time_base), stream=stream)
            resampler = av.AudioResampler(format="flt", layout="mono", rate=RATE)
            blocks, have, skip = [], 0, None
            for frame in container.decode(stream):
                cancel.check()
                if skip is None:
                    skip = max(0, int((wanted - (frame.time if frame.time is not None else wanted)) * RATE))
                for piece in resampler.resample(frame):
                    block = piece.to_ndarray().reshape(-1)
                    blocks.append(block)
                    have += len(block)
                if have >= skip + int(seconds * RATE):
                    break
    except Exception:
        log.error(f"sound at {start} s of {path}")
        return None
    if not blocks:
        return None
    sound = numpy.concatenate(blocks)[skip:skip + int(seconds * RATE)]
    count = len(sound) // STEP
    if not count:
        return None
    return numpy.sqrt(numpy.mean(sound[:count * STEP].reshape(count, STEP).astype("float64") ** 2, axis=1))


def same_sound(one, other):
    """0..1: how well the loudness of one follows the other, at the best shift. None for silence."""
    import numpy
    if one is None or other is None:
        return None
    short, long = sorted((one, other), key=len)
    if len(short) < 10 or short.std() < 1e-4:
        return None
    best = None
    for shift in range(len(long) - len(short) + 1):
        part = long[shift:shift + len(short)]
        if part.std() < 1e-4:
            continue
        match = float(numpy.corrcoef(short, part)[0, 1])
        best = match if best is None else max(best, match)
    return 0.0 if best is None else max(best, 0.0)


def same_picture(one, other) -> str:
    """"same", "near" or "far"."""
    import numpy
    difference = numpy.abs(one - other)
    average, changed = float(difference.mean()), float((difference > 40).mean())
    if average < 6 and changed < 0.02:
        return "same"
    return "far" if average > 14 or changed > 0.10 else "near"


def verdict(a, b, cache: dict) -> str:
    """"same", "different" or "unsure" for two video items with known, nearly equal durations."""
    length = min(a.cache["video"]["duration"], b.cache["video"]["duration"])

    def taken(item, kind, moment, function):
        key = (str(item.path), kind, moment)
        if key not in cache:
            cache[key] = function()
        return cache[key]

    sounds, pictures = [], []
    for place in PLACES:
        cancel.check()
        moment = round(max(0.0, min(length * place, length - SECONDS)), 2)
        first = taken(a, "picture", moment, lambda: picture(a.path, moment))
        second = taken(b, "picture", moment, lambda: picture(b.path, moment))
        seen_here = None if first is None or second is None else same_picture(first, second)
        if seen_here:
            pictures.append(seen_here)
        sound = same_sound(taken(a, "sound", moment, lambda: loudness(a.path, moment, SECONDS)),
                           taken(b, "wide", moment, lambda: loudness(b.path, max(0.0, moment - SLACK),
                                                                      SECONDS + 2 * SLACK)))
        if sound is not None:
            sounds.append(sound)
        # two places that clearly differ settle it: the rest of the file is not read
        if sum(s < 0.5 for s in sounds) >= 2 or (not sounds and pictures.count("far") >= 2):
            return "different"
    far = pictures.count("far")
    if len(sounds) >= 3:
        if sum(s < 0.9 for s in sounds) <= 1 and min(sounds) >= 0.6 and far <= 1:
            return "same"
        return "different" if sorted(sounds)[len(sounds) // 2] < 0.7 else "unsure"
    # without sound, pictures can only tell files apart: two lessons may look exactly alike
    return "different" if far >= 2 else "unsure"
