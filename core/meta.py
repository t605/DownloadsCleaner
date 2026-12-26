"""What the files themselves say: PDF fields and first pages, video length, size, sound, streams."""
import hashlib
import logging
import re
from pathlib import Path

from .i18n import tr
from . import names

logging.getLogger("pypdf").setLevel(logging.CRITICAL)

GARBAGE = re.compile(r"(admin|user|пользовател|microsoft|windows|word|acrobat|adobe|scanner|owner|root|asus|lenovo|"
                     r"hewlett|canon|epson|calibre|unknown|untitled|безымянный|\.docx?|\.pptx?|\.indd|@|http|www\.)", re.I)


def md5(path: Path, progress=None) -> str:
    digest = hashlib.md5()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
            if progress:
                progress()
    return digest.hexdigest()


def pdf_info(path: Path) -> dict:
    info = {"title": "", "author": "", "text": ""}
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            reader.decrypt("")
        fields = reader.metadata or {}
        info["title"] = str(fields.get("/Title") or "").strip()
        info["author"] = str(fields.get("/Author") or "").strip()
        parts = []
        for page in reader.pages[:3]:
            parts.append(page.extract_text() or "")
            if sum(map(len, parts)) > 4000:
                break
        info["text"] = "\n".join(parts)[:6000]
    except Exception:  # a broken PDF is simply a PDF that tells us nothing
        pass
    return info


def pdf_author_title(path: Path, known: dict):
    """(author, title, note) for a PDF: the file name first, then its fields, then its first pages."""
    stem = names.clean_stem(path.stem)
    author, title = names.split_author_title(path.stem, "pdf", known)
    if author:
        return author, title, tr("из имени файла")
    info = pdf_info(path)
    note = ""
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
            note = tr("автор из текста PDF, проверьте")
    if not author:
        return "", stem, ""
    meta_title = info["title"]
    if meta_title and len(meta_title) > 5 and not GARBAGE.search(meta_title) and not names.is_meaningless(meta_title):
        if names.is_meaningless(stem):
            return author, meta_title, note
    if names.is_meaningless(stem):
        for line in info["text"].splitlines():
            line = " ".join(line.split())
            if 10 <= len(line) <= 120 and names.norm(author) not in names.norm(line):
                return author, line, note + tr("; название из текста, проверьте")
        return author, stem, note
    title = re.sub(rf"(?i)(?<!\w){re.escape(author)}(?!\w)", "", stem).strip(" .-,()") or stem
    return author, title, note


def video_info(path: Path) -> dict:
    """duration (seconds), width, height, audio. Zeros when the file cannot be read."""
    info = {"duration": 0.0, "width": 0, "height": 0, "audio": False}
    try:
        import av
        with av.open(str(path)) as container:
            if container.duration:
                info["duration"] = container.duration / 1_000_000
            if container.streams.video:
                codec = container.streams.video[0].codec_context
                info["width"], info["height"] = codec.width, codec.height
            info["audio"] = bool(container.streams.audio)
    except Exception:
        pass
    return info


def stream_hash(path: Path) -> str:
    """md5 of the video and sound packets only, so that other labels in the file do not matter."""
    try:
        import av
        with av.open(str(path)) as container:
            streams = [s for s in container.streams if s.type in ("video", "audio")]
            if not any(s.type == "video" for s in streams):
                return ""
            digests = {s.index: hashlib.md5() for s in streams}
            for packet in container.demux(streams):
                if packet.size:
                    digests[packet.stream.index].update(bytes(packet))
            return "|".join(f"{s.type}:{digests[s.index].hexdigest()}"
                            for s in sorted(streams, key=lambda s: (s.type, s.index)))
    except Exception:
        return ""
