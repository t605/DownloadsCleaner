"""Is everything in one video also in the other? The whole sound is compared, ten seconds at a time, and a
picture every minute. Nothing short of that is enough to offer a recording for deletion."""
from dataclasses import dataclass, field

from . import alike, cancel, log, meta

RATE = 8000
PER_SECOND = 50                 # loudness values
HOP = RATE // PER_SECOND
WINDOW = 10 * PER_SECOND        # one piece that is looked for in the other file
NEAR = 2 * PER_SECOND           # how far it is looked for first; then everywhere
PART = 2 * PER_SECOND           # no piece of this length inside a window may differ
QUIET = 0.003                   # below this there is nothing to hear
STEP_OVER = PER_SECOND // 2     # where one file has a pause the other has not, half a second may fit neither side
TAIL = 1.5                      # seconds at the very end that a copy may miss
OTHER = 0.2                     # with this share of the file missing it is another recording,
OTHER_LONG = 600                # unless that is no more than ten minutes
OTHER_ALWAYS = 0.4              # and with this share it is another one in any case
MINUTE = 60                     # a picture is compared once in so many seconds
FRAME = (160, 90)
REMEMBERED = 6                  # sound of so many files is kept while pairs are compared


@dataclass
class Result:
    status: str                 # "same", "differs", "other" (another recording), "unsure" (cannot be told)
    places: list = field(default_factory=list)   # [what, from, to, from in the file that stays]; seconds
    extra: float = 0.0          # seconds by which the file that stays is longer

    def as_list(self):
        return [self.status, self.places, self.extra]


def envelope(path, track=0, progress=None):
    """The loudness of the whole sound track, PER_SECOND values a second; None when there is no sound.
    A piece that cannot be decoded is left silent, so that the times stay right."""
    import av
    import numpy
    done, rest, have = [], numpy.zeros(0, dtype="float32"), 0
    with meta.open_media(path) as container:
        if len(container.streams.audio) <= track:
            return None
        stream = container.streams.audio[track]
        start = alike._start(stream)
        total = (container.duration or 0) / 1_000_000
        resampler = av.AudioResampler(format="flt", layout="mono", rate=RATE)
        percent = -1

        def reduce(block):
            count = len(block) // HOP
            if count:
                shaped = block[:count * HOP].reshape(count, HOP).astype("float64")
                done.append(numpy.sqrt(numpy.mean(shaped ** 2, axis=1)).astype("float32"))
            return block[count * HOP:]

        for packet in container.demux(stream):
            cancel.check()
            try:
                frames = packet.decode()
            except av.FFmpegError:
                continue
            for frame in frames:
                if frame.time is not None:
                    gap = int((frame.time - start) * RATE) - have
                    if RATE // 5 < gap < RATE * 3600:
                        rest = reduce(numpy.concatenate((rest, numpy.zeros(gap, dtype="float32"))))
                        have += gap
                    if progress and total and int(100 * frame.time / total) > percent:
                        percent = min(99, int(100 * frame.time / total))
                        progress(percent)
                frame.pts = None  # the resampler must not mind a jump in the times
                pieces = [piece.to_ndarray().reshape(-1) for piece in resampler.resample(frame)]
                if pieces:
                    have += sum(map(len, pieces))
                    rest = numpy.concatenate((rest, *pieces))
                    if len(rest) >= RATE:
                        rest = reduce(rest)
        for piece in resampler.resample(None):
            rest = numpy.concatenate((rest, piece.to_ndarray().reshape(-1)))
        reduce(rest)
    return numpy.concatenate(done) if done else None


class _Sound:
    """One track prepared for looking a window up anywhere in it."""

    def __init__(self, values):
        import numpy
        self.values = values
        self.padded = numpy.concatenate((numpy.zeros(NEAR), values, numpy.zeros(NEAR + WINDOW))).astype("float64")
        self._spectrum = {}

    def near(self, window, expected):
        """(match, start) of the best place within NEAR of the expected one."""
        import numpy
        low = min(max(0, expected), len(self.values))  # in padded numbers: expected - NEAR + NEAR
        part = self.padded[low:low + 2 * NEAR + len(window)]
        if len(part) < len(window):
            return 0.0, expected
        rows = numpy.lib.stride_tricks.sliding_window_view(part, len(window))
        rows = rows - rows.mean(axis=1, keepdims=True)
        centred = window - window.mean()
        scale = numpy.linalg.norm(rows, axis=1) * numpy.linalg.norm(centred)
        match = numpy.divide(rows @ centred, scale, out=numpy.zeros(len(rows)), where=scale > 1e-9)
        best = int(match.argmax())
        return float(match[best]), low - NEAR + best

    def anywhere(self, window):
        """(match, start) of the best place in the whole track."""
        import numpy
        signal, length = self.padded, len(window)
        size = 1 << (len(signal) + length).bit_length()
        if (size, length) not in self._spectrum:
            sums = numpy.concatenate(([0.0], numpy.cumsum(signal)))
            squares = numpy.concatenate(([0.0], numpy.cumsum(signal ** 2)))
            total = sums[length:] - sums[:-length]
            spread = numpy.maximum(squares[length:] - squares[:-length] - total ** 2 / length, 0)
            self._spectrum[size, length] = numpy.fft.rfft(signal, size), numpy.sqrt(spread)
        spectrum, spread = self._spectrum[size, length]
        centred = window - window.mean()
        found = numpy.fft.irfft(spectrum * numpy.conj(numpy.fft.rfft(centred, size)), size)[:len(spread)]
        scale = spread * numpy.linalg.norm(centred)
        match = numpy.divide(found, scale, out=numpy.zeros(len(spread)), where=scale > 1e-6)
        best = int(match.argmax())
        return float(match[best]), best - NEAR

    def at(self, start, length):
        low = max(0, start + NEAR)
        return self.padded[low:low + length]

    def alike(self, window, start, match) -> bool:
        """Is the window really there: as a whole and in every two seconds of it."""
        import numpy
        there = self.at(start, len(window))
        if len(there) < len(window) or not there.any():
            return False
        gain = float(window @ there) / float(there @ there)
        wrong = window - gain * there
        if window.std() < 0.1 * window.mean():  # one even tone: only the levels can be compared
            return bool(numpy.linalg.norm(wrong) <= 0.15 * numpy.linalg.norm(window))
        if match < 0.9:
            return False
        for low in range(0, len(window), PART):
            here = window[low:low + PART]
            if here.max() >= QUIET and numpy.linalg.norm(wrong[low:low + PART]) > 0.5 * numpy.linalg.norm(here):
                return False
        return True


def _most_lost(length):
    """How much of a file may be missing in the other one for the two to still be one recording; the unit
    of `length` is the unit of the answer. `length` of ten minutes is OTHER_LONG * PER_SECOND."""
    return min(OTHER_ALWAYS * length, max(OTHER * length, OTHER_LONG * PER_SECOND))


def sound_places(goes, stays):
    """Looks up every ten seconds of `goes` in `stays`. Returns (missing [from, to] pairs in values of
    goes, {window start: shift}); the first is None when too much is missing for one recording."""
    goes = goes.astype("float64")
    if 0 < len(goes) - len(stays) <= TAIL * PER_SECOND:
        goes = goes[:len(stays)]
    other = _Sound(stays)
    length = min(WINDOW, len(goes))
    starts = list(range(0, len(goes) - length + 1, length))
    if starts and starts[-1] + length < len(goes):
        starts.append(len(goes) - length)  # the end is looked at too
    missing, shifts, shift, lost = [], {}, 0, 0
    allowed = _most_lost(len(goes)) / length
    for start in starts:
        cancel.check()
        window = goes[start:start + length]
        if window.max() < QUIET:
            there = other.at(start + shift, length)
            found = bool(len(there)) and there.max() < 3 * QUIET
        else:
            match, where = other.near(window, start + shift)
            found = other.alike(window, where, match)
            if not found:
                match, where = other.anywhere(window)
                found = other.alike(window, where, match)
            if found:
                shift = where - start
        if found:
            shifts[start] = shift
            continue
        lost += 1
        if missing and start <= missing[-1][1]:
            missing[-1][1] = start + length
        else:
            missing.append([start, start + length])
        if lost > allowed:
            return None, shifts
    missing = [m for m in missing if not _only_shifted(goes, other, m, shifts, length)]
    return missing, shifts


def _only_shifted(goes, other, place, shifts, length) -> bool:
    """One window that holds the spot where the other file has a pause more or less: every half second
    of it is there, some at the shift before that spot and some at the shift after it."""
    import numpy
    low, high = place
    before = [s for s in shifts if s < low]
    after = [s for s in shifts if s >= high]
    if high - low > length or not before or not after:
        return False
    sides = shifts[max(before)], shifts[min(after)]
    if abs(sides[0] - sides[1]) <= PER_SECOND // 5:
        return False
    window = goes[low:high]
    level = max(float(window.mean()), QUIET)
    neighbour = goes[max(before):max(before) + length]  # how much louder one file is: from the window before
    there = other.at(max(before) + sides[0], len(neighbour))
    if len(there) != len(neighbour) or not there.any():
        return False
    gain = float(neighbour @ there) / float(there @ there)
    wrong = 0
    for start in range(0, len(window), STEP_OVER):
        here = window[start:start + STEP_OVER]
        if here.max() < QUIET:
            continue
        errors = []
        for shift in sides:
            for nudge in range(-3, 4):
                there = other.at(low + start + shift + nudge, len(here))
                if len(there) == len(here) and there.any():
                    errors.append(numpy.linalg.norm(here - gain * there) / max(numpy.linalg.norm(here),
                                                                              level * len(here) ** 0.5))
        wrong += not errors or min(errors) > 0.35
    return wrong <= 1


def _picture_places(goes, stays, duration, shifts, missing, progress):
    """A picture every minute and one at the very end; [what, from, to, from in stays] where they differ."""
    moments = [float(t) for t in range(MINUTE // 2, int(duration) - 1, MINUTE)]
    moments += [round(max(0.0, duration - 2), 2)]
    if duration < MINUTE:
        moments += [round(duration * 0.5, 2)]
    places = []
    for number, moment in enumerate(sorted(set(moments))):
        cancel.check()
        if progress:
            progress(int(100 * number / len(moments)))
        value = int(moment * PER_SECOND)
        if any(low <= value < high for low, high in missing):
            continue  # already reported: the sound differs here
        before = [s for s in shifts if s <= value]
        shift = shifts[max(before)] / PER_SECOND if before else 0.0
        first = alike.picture(goes, moment, FRAME)
        if first is None:
            continue  # nothing to see in the file that goes
        for nudge in (0.0, -0.5, 0.5, -1.0, 1.0, -2.0, 2.0):
            second = alike.picture(stays, max(0.0, moment + shift + nudge), FRAME)
            if second is not None and alike.same_frame(first, second):
                break
        else:
            low = max(0.0, moment - MINUTE / 2)
            high = min(duration, moment + MINUTE / 2)
            if places and low <= places[-1][2]:
                places[-1][2] = high
            else:
                places.append(["picture", low, high, max(0.0, low + shift)])
    return places


def compare(goes, stays, sounds=None, progress=None) -> Result:
    """goes, stays: video items whose "video" facts are known. Is everything in `goes` also in `stays`?
    sounds: envelopes already read, kept between pairs. progress(percent, stage)."""
    sounds = {} if sounds is None else sounds

    def sound_of(item, track, stage):
        key = (str(item.path), track)
        if key not in sounds:
            while len(sounds) >= REMEMBERED:
                del sounds[next(iter(sounds))]
            sounds[key] = envelope(item.path, track,
                                   progress and (lambda percent: progress(percent, stage)))
        return sounds[key]

    tracks = goes.cache["video"]["audio"]
    if not tracks:
        return Result("unsure")  # without sound nothing can prove that two lessons are one
    places, shifts, missing_all, longest, heard_until = [], {}, [], 0.0, 0.0
    for track in range(tracks):
        mine = sound_of(goes, track, 1)
        theirs = sound_of(stays, track, 2)
        if mine is None or theirs is None or len(mine) < PER_SECOND:
            return Result("unsure")
        loud = [mine[low:low + WINDOW].max() >= QUIET for low in range(0, len(mine), WINDOW)]
        if not any(loud) or sum(loud) < 0.2 * len(loud):
            return Result("unsure")  # mostly silence: it proves nothing
        missing, found = sound_places(mine, theirs)
        if missing is None:
            return Result("other")
        for low, high in missing:
            before = [s for s in found if s <= low]
            shift = found[max(before)] if before else 0
            place = ["sound", low / PER_SECOND, high / PER_SECOND, max(0, low + shift) / PER_SECOND]
            if place not in places:
                places.append(place)
        missing_all += missing
        shifts = shifts or found
        longest = max(longest, (len(theirs) - len(mine)) / PER_SECOND)
        heard_until = heard_until or len(mine) / PER_SECOND
    duration = goes.cache["video"]["duration"]
    duration = min(duration, heard_until) if heard_until else duration  # a file that was cut off
    if goes.cache["video"]["width"] and stays.cache["video"]["width"]:
        places += _picture_places(goes.path, stays.path, duration, shifts, missing_all,
                                  progress and (lambda percent: progress(percent, 3)))
    elif goes.cache["video"]["width"]:
        return Result("unsure")
    places.sort(key=lambda p: p[1])
    lost = sum(p[2] - p[1] for p in places)
    if lost > _most_lost(duration * PER_SECOND) / PER_SECOND:
        return Result("other")
    log.write(f"whole comparison: {goes.shown} in {stays.shown}: {places or 'everything found'}")
    return Result("differs" if places else "same", places, round(longest, 1))


HEAD_AT = 180       # seconds from the start, past any opening tune
HEAD = 30


def head(path):
    """The sound of half a minute at a fixed place: it finds copies of different length."""
    found = alike.loudness(path, HEAD_AT, HEAD)
    if found is None or len(found) < HEAD * 10 - 5 or found.max() < QUIET:
        return []
    return [round(float(v), 5) for v in found[:HEAD * 10 - 5]]


def clock(seconds: float) -> str:
    seconds = int(seconds)
    hours, minutes = seconds // 3600, seconds // 60 % 60
    return f"{hours}:{minutes:02}:{seconds % 60:02}" if hours else f"{minutes}:{seconds % 60:02}"
