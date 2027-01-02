"""What the files themselves say: PDF fields and first pages, video length, size, sound, streams."""
import hashlib
import logging
import re
from pathlib import Path

from .i18n import tr
from . import cancel, names

logging.getLogger("pypdf").setLevel(logging.CRITICAL)

GARBAGE = re.compile(r"(admin|user|пользовател|microsoft|windows|word|acrobat|adobe|scanner|owner|root|asus|lenovo|"
                     r"hewlett|canon|epson|calibre|unknown|untitled|безымянный|\.docx?|\.pptx?|\.indd|@|http|www\.)", re.I)


# only real video containers: a playlist named .mp4 must not make us read other files or go online
SAFE_OPEN = {"format_whitelist": "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,mpegts,mpeg,flv,asf",
             "protocol_whitelist": "file"}
FIELD_LIMIT = 300


def open_media(path: Path):
    import av
    return av.open(str(path), options=dict(SAFE_OPEN))


def md5(path: Path) -> str:
    digest = hashlib.md5()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            cancel.check()
            digest.update(block)
    return digest.hexdigest()


def pdf_info(path: Path) -> dict:
    info = {"title": "", "author": "", "text": ""}
    try:
        from pypdf import PdfReader
        with open(path, "rb") as stream:  # a file object is read piece by piece, a path is loaded whole
            reader = PdfReader(stream)
            if reader.is_encrypted:
                reader.decrypt("")
            fields = reader.metadata or {}
            info["title"] = str(fields.get("/Title") or "")[:FIELD_LIMIT].strip()
            info["author"] = str(fields.get("/Author") or "")[:FIELD_LIMIT].strip()
            parts = []
            for page in reader.pages[:3]:
                cancel.check()
                parts.append(page.extract_text() or "")
                if sum(map(len, parts)) > 4000:
                    break
            info["text"] = "\n".join(parts)[:6000]
    except Exception:  # a broken PDF is simply a PDF that tells us nothing
        pass
    return info


def _readable(line: str) -> bool:
    letters = sum(c.isalpha() for c in line)
    return (letters >= 5 and letters >= len(line.replace(" ", "")) * 0.6 and len(line) <= 160
            and bool(re.search(r"(?i)[аеёиоуыэюяaeiouy]", line)) and not GARBAGE.search(line)
            and not re.match(r"(?i)\s*(автор|author|оглавление|содержание|contents)\b", line))


def pdf_heading(path: Path) -> str:
    """The title written on the first page: its largest text, '' when the page has no text at all."""
    chunks = []  # (height on the page, size, text)

    def visit(text, cm, tm, font, size):
        if text.strip():
            scale = abs(tm[3] or tm[0] or 1) * abs(cm[3] or cm[0] or 1)
            chunks.append((tm[4] * cm[1] + tm[5] * cm[3] + cm[5], size * scale, text))

    try:
        from pypdf import PdfReader
        with open(path, "rb") as stream:
            reader = PdfReader(stream)
            if reader.is_encrypted:
                reader.decrypt("")
            for page in reader.pages[:2]:
                cancel.check()
                page.extract_text(visitor_text=visit)
                if chunks:
                    break
    except Exception:
        return ""
    lines = []  # [height, size, text], in the order of the page
    for height, size, text in chunks:
        if lines and abs(lines[-1][0] - height) < max(size, lines[-1][1]) * 0.5:
            lines[-1][1] = max(lines[-1][1], size)
            lines[-1][2] += text
        else:
            lines.append([height, size, text])
    usable = [(size, " ".join(text.split())) for _, size, text in lines]
    usable = [(size, text) for size, text in usable if _readable(text)]
    if not usable:
        return ""
    largest = max(size for size, _ in usable)
    start = next(i for i, (size, _) in enumerate(usable) if size >= largest * 0.95)
    block = [usable[start][1]]
    heading_size = any(size < largest * 0.85 for size, _ in usable)  # else it is all plain text
    for size, text in usable[start + 1:start + 3]:
        if not (heading_size and size >= largest * 0.85 or block[-1].split()[-1].lower() in names.DANGLING):
            break
        block.append(text)
    return " ".join(block)


def pdf_author_title(path: Path, known: dict, stem: str = ""):
    """(author, title, note, guessed) for a PDF: the file name first, then its fields, then its first pages."""
    stem = stem or path.stem  # the caller may give the name already turned into Russian
    author, title = names.split_author_title(stem, "pdf", known)
    stem = names.clean_stem(stem)
    if author:
        return author, title, tr("из имени файла"), False
    info = pdf_info(path)
    note, guessed = "", False
    meta_author = info["author"].split(";")[0].split(",")[0].strip()
    if meta_author and not GARBAGE.search(meta_author) and names.looks_like_person(meta_author, known, from_field=True):
        author, note = meta_author, tr("автор из полей PDF")
    if not author:
        lines = [" ".join(line.split()) for line in info["text"].splitlines() if line.strip()]
        for line in lines[:60]:
            match = re.match(r"(?i)^(?:автор|авторы|author|by)\s*[:\-—]?\s+(.{3,60})$", line)
            if match and names.looks_like_person(match.group(1).strip(" ."), known):
                author = match.group(1).strip(" .")
                break
            words = line.split()
            if 2 <= len(words) <= 3 and any(names.INITIAL.match(w) for w in words) \
                    and names.looks_like_person(line, known):
                author = line
                break
        if not author:
            author = names.find_known(info["text"][:1500], known)
        if author:
            note, guessed = tr("автор из текста PDF, проверьте"), True
    if not author:
        return "", stem, "", False
    meta_title = info["title"]
    if meta_title and len(meta_title) > 5 and not GARBAGE.search(meta_title) and not names.is_meaningless(meta_title):
        if names.is_meaningless(stem):
            return author, meta_title, note, guessed
    if names.is_meaningless(stem):
        for line in info["text"].splitlines():
            line = " ".join(line.split())
            if 10 <= len(line) <= 120 and names.norm(author) not in names.norm(line):
                return author, line, note + tr("; название из текста, проверьте"), True
        return author, stem, note, guessed
    title = re.sub(rf"(?i)(?<!\w){re.escape(author)}(?!\w)", "", stem).strip(" .-,()") or stem
    return author, title, note, guessed


def video_info(path: Path) -> dict:
    """duration (seconds), width, height, audio (number of sound tracks). Zeros when the file cannot be read."""
    info = {"duration": 0.0, "width": 0, "height": 0, "audio": 0}
    try:
        with open_media(path) as container:
            if container.duration:
                info["duration"] = container.duration / 1_000_000
            if container.streams.video:
                codec = container.streams.video[0].codec_context
                info["width"], info["height"] = codec.width, codec.height
            info["audio"] = len(container.streams.audio)
    except Exception:
        pass
    return info


def broken(item) -> str:
    """Why this file is of no use as it is: it is empty or does not open. "" when it looks all right."""
    if not item.size:
        return tr("файл пустой")
    if item.kind == "video":
        info = item.cache.get("video") or video_info(item.path)
        if not info["duration"] or not (info["width"] or info["audio"]):
            return tr("видео не открывается")
    elif item.kind == "pdf":
        try:
            from pypdf import PdfReader
            with open(item.path, "rb") as stream:
                reader = PdfReader(stream)
                if not reader.is_encrypted:
                    len(reader.pages)
        except Exception:
            return tr("PDF не открывается")
    return ""


def stream_hash(path: Path) -> str:
    """md5 of the video and sound packets only, so that other labels in the file do not matter.
    '' when it cannot be told: no video, or a stream without any data."""
    try:
        with open_media(path) as container:
            streams = [s for s in container.streams if s.type in ("video", "audio")]
            if not any(s.type == "video" for s in streams):
                return ""
            digests = {s.index: hashlib.md5() for s in streams}
            filled = set()
            for packet in container.demux(streams):
                cancel.check()
                if packet.size:
                    digests[packet.stream.index].update(bytes(packet))
                    filled.add(packet.stream.index)
            if len(filled) < len(streams):
                return ""
            return "|".join(f"{s.type}:{digests[s.index].hexdigest()}"
                            for s in sorted(streams, key=lambda s: (s.type, s.index)))
    except Exception:
        return ""


def extras_hash(path: Path) -> str:
    """What the file holds besides picture and sound: "none", a fingerprint, or '' when it cannot be told."""
    try:
        with open_media(path) as container:
            others = [s for s in container.streams if s.type in ("subtitle", "attachment")]
            if not others:
                return "none"
            digest = hashlib.md5()
            for stream in others:
                digest.update(f"{stream.type}:{sorted(stream.metadata.items())}".encode("utf-8", "replace"))
            subtitles = [s for s in others if s.type == "subtitle"]
            if subtitles:
                for packet in container.demux(subtitles):
                    cancel.check()
                    if packet.size:
                        digest.update(bytes(packet))
            return digest.hexdigest()
    except Exception:
        return ""


GAP = 5.0  # seconds without any data in the middle of a stream


def has_hole(path: Path, block=32 * 1024) -> bool:
    """A long run of zeros: what an unfinished or damaged download leaves behind. A run of twice
    the block size is always found; containers skip such places silently."""
    empty = bytes(block)
    with open(path, "rb") as stream:
        for data in iter(lambda: stream.read(block), b""):
            cancel.check()
            if data == empty:
                return True
    return False


def complete(path: Path, duration: float) -> bool:
    """True when the picture and the sound really last as long as the file says: not cut off,
    no hole in the middle, no stretch of zeros left by an unfinished download. When in doubt, False."""
    try:
        if has_hole(path):
            return False
        with open_media(path) as container:
            streams = [s for s in container.streams if s.type in ("video", "audio")]
            wanted = [s.index for s in streams]  # read now: the streams close with the file
            first, last, reached = {}, {}, {}
            for packet in container.demux(streams):
                cancel.check()
                if not packet.size or packet.pts is None:
                    continue
                index, start = packet.stream.index, float(packet.pts * packet.time_base)
                length = float((packet.duration or 0) * packet.time_base)
                order = start if packet.dts is None else float(packet.dts * packet.time_base)
                if order - reached.get(index, order) > GAP:
                    return False
                reached[index] = max(reached.get(index, order), order + length)
                if packet.stream.type == "video" and packet.size > 16:
                    data = bytes(packet)
                    if data.count(0) == len(data):
                        return False
                first[index] = min(first.get(index, start), start)
                last[index] = max(last.get(index, start + length), start + length)
    except Exception:
        return False
    needed = duration - max(1.0, min(2.0, duration * 0.02))
    return bool(wanted) and all(i in last and last[i] - first[i] >= needed for i in wanted)
