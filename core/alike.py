"""Are two videos one recording? Their sound and pictures are compared at several places; equal length
or a similar name proves nothing."""
from . import cancel, log, meta

PLACES = (0.07, 0.19, 0.31, 0.43, 0.55, 0.67, 0.79, 0.91)
SECONDS = 5             # of sound compared at each place
SLACK = 4               # seconds a part of one copy may be shifted against the other
RATE = 8000
STEP = RATE // 10       # loudness is measured ten times a second
SIZE = (64, 36)


def _start(stream) -> float:
    return float(stream.start_time * stream.time_base) if stream.start_time else 0.0


def picture(path, moment: float, size=SIZE):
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
                if frame.time is None or frame.time >= wanted - 0.001 or number > 3000:
                    break
            if shown is None:
                return None
            small = shown.reformat(width=size[0], height=size[1], format="gray", interpolation="AREA")
            plane = small.planes[0]
            rows = numpy.frombuffer(bytes(plane), dtype=numpy.uint8).reshape(size[1], plane.line_size)
            return rows[:, :size[0]].astype("int16")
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


def same_frame(one, other) -> bool:
    """The same picture, allowing for another quality."""
    import numpy
    difference = numpy.abs(one - other)
    return float(difference.mean()) <= 12 and float((difference > 40).mean()) <= 0.04


def could_be_one(a, b) -> bool:
    """A quick look at a few places, so that plainly different recordings are not read from start to end.
    Only "no" means something here: "yes" is decided by compare.py, which reads everything."""
    length = min(a.cache["video"]["duration"], b.cache["video"]["duration"])
    compared = differ = 0
    for place in PLACES:
        cancel.check()
        moment = round(max(0.0, min(length * place, length - SECONDS)), 2)
        sound = same_sound(loudness(a.path, moment, SECONDS),
                           loudness(b.path, max(0.0, moment - SLACK), SECONDS + 2 * SLACK))
        if sound is not None:
            compared += 1
            differ += sound < 0.5
        if differ > len(PLACES) // 2:
            return False
    return differ <= compared // 2
