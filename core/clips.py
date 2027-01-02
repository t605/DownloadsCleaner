"""A short piece of a video, cut out so that a player opens right at the place where two copies differ.
The videos themselves are only read."""
import time
from pathlib import Path

from . import alike, compare, meta
from .paths import data_dir

BEFORE = 15             # seconds shown around the place
LONGEST = 15 * 60


def folder() -> Path:
    """Where the pieces are kept; yesterday's are removed."""
    result = data_dir() / "clips"
    result.mkdir(exist_ok=True)
    for old in result.iterdir():
        try:
            if time.time() - old.stat().st_mtime > 24 * 3600:
                old.unlink()
        except OSError:
            pass  # a player still holds it
    return result


def cut(path: Path, start: float, end: float, label: str) -> Path:
    """The file from a little before `start` to a little after `end`, copied without encoding anew."""
    import av
    suffix = path.suffix.lower() if path.suffix.lower() in (".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi") else ".mkv"
    target = folder() / f"{label} {compare.clock(start).replace(':', '-')}{suffix}"
    begin = max(0.0, start - BEFORE)
    stop = min(end + BEFORE, begin + LONGEST)
    with meta.open_media(path) as source, av.open(str(target), "w") as out:
        streams = [s for s in source.streams if s.type in ("video", "audio")]
        copies = {s.index: out.add_stream_from_template(s) for s in streams}
        key = next((s for s in streams if s.type == "video"), streams[0])
        zero = alike._start(key)
        source.seek(int((zero + begin) / key.time_base), stream=key)
        base = None
        for packet in source.demux(streams):
            if packet.dts is None:
                continue
            at = float(packet.dts * packet.time_base)
            if base is None:
                base = at
            if at - zero > stop:
                if packet.stream.index == key.index:
                    break
                continue
            shift = int(base / packet.time_base)
            if packet.dts - shift < 0:
                continue
            packet.dts -= shift
            if packet.pts is not None:
                packet.pts -= shift
            packet.stream = copies[packet.stream.index]
            out.mux(packet)
    return target
