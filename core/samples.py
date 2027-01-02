"""Tiny made-up videos and PDFs for the tests and the self check."""
from fractions import Fraction
from pathlib import Path


def video(path: Path, seconds=2, width=160, height=120, audio=True, shade=60, title="", voice=0):
    """voice: a number above 0 gives the recording its own made-up "speech"; 0 is silence."""
    import av
    import numpy
    loud = numpy.zeros(int(seconds * 8000) + 1024, dtype="float32")
    if voice:  # bursts like words, with pauses between them
        random, at = numpy.random.default_rng(voice), 0
        while at < len(loud):
            length = int(random.uniform(0.1, 0.5) * 8000)
            part = loud[at:at + length]
            part[:] = random.normal(0, random.uniform(0.05, 0.3), len(part))
            at += length + int(random.uniform(0.05, 0.4) * 8000)
    with av.open(str(path), "w") as container:
        if title:
            container.metadata["title"] = title
        picture = container.add_stream("mpeg4", rate=10)
        context = picture.codec_context
        context.width, context.height, context.pix_fmt = width, height, "yuv420p"
        sound = container.add_stream("aac", rate=8000, layout="mono") if audio else None
        for number in range(int(seconds * 10)):
            frame = av.VideoFrame(width, height, "yuv420p")
            for index, plane in enumerate(frame.planes):
                plane.update(bytes([(shade + number * 3) % 256 if index == 0 else 128]) * plane.buffer_size)
            container.mux(picture.encode(frame))
        container.mux(picture.encode())
        if sound:
            position = 0
            while position < seconds * 8000:
                chunk = av.AudioFrame(format="fltp", layout="mono", samples=1024)
                data = loud[position:position + 1024].tobytes()
                chunk.planes[0].update(data.ljust(chunk.planes[0].buffer_size, b"\0")[:chunk.planes[0].buffer_size])
                chunk.sample_rate, chunk.pts, chunk.time_base = 8000, position, Fraction(1, 8000)
                container.mux(sound.encode(chunk))
                position += 1024
            container.mux(sound.encode())


_app = None


def slide_video(path: Path, lines, seconds=4, width=1280, height=720):
    """A video that shows a title slide: the first line large, the others smaller."""
    import av
    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    from PySide6.QtWidgets import QApplication

    global _app
    _app = QApplication.instance() or QApplication([])  # needed to draw letters
    image = QImage(width, height, QImage.Format.Format_Grayscale8)
    image.fill(QColor("#101830"))
    painter = QPainter(image)
    painter.setPen(QColor("white"))
    top = height // 3
    for number, line in enumerate(lines):
        font = QFont("Arial")
        font.setPixelSize(height // 12 if number == 0 else height // 22)
        painter.setFont(font)
        painter.drawText(width // 12, top, line)
        top += height // 6
    painter.end()
    data, stride = bytes(image.constBits()), image.bytesPerLine()
    with av.open(str(path), "w") as container:
        stream = container.add_stream("mpeg4", rate=10)
        context = stream.codec_context
        context.width, context.height, context.pix_fmt, context.bit_rate = width, height, "yuv420p", 4_000_000
        for _ in range(int(seconds * 10)):
            frame = av.VideoFrame(width, height, "gray")
            plane = frame.planes[0]
            rows = b"".join(data[y * stride:y * stride + width].ljust(plane.line_size, b"\0") for y in range(height))
            plane.update(rows)
            container.mux(stream.encode(frame.reformat(format="yuv420p")))
        container.mux(stream.encode())


def sound_video(sound: Path, path: Path):
    """An .mp4 with the sound of the given recording (made by the checks, so it is trusted)."""
    import av

    with av.open(str(sound)) as source, av.open(str(path), "w") as container:
        stream = container.add_stream("aac", rate=16000, layout="mono")
        resampler = av.AudioResampler(format="fltp", layout="mono", rate=16000)
        for frame in source.decode(audio=0):
            for piece in resampler.resample(frame):
                container.mux(stream.encode(piece))
        container.mux(stream.encode())


def pdf(path: Path, author="", title="", text="Sample page"):
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})})
    content = DecodedStreamObject()
    lines = "".join(f"BT /F1 12 Tf 20 {260 - 20 * n} Td ({line}) Tj ET\n" for n, line in enumerate(text.split("\n")))
    content.set_data(lines.encode("latin-1", "replace"))
    page[NameObject("/Contents")] = writer._add_object(content)
    writer.add_metadata({key: value for key, value in (("/Author", author), ("/Title", title)) if value})
    with open(path, "wb") as stream:
        writer.write(stream)
