"""Tiny made-up videos and PDFs for the tests and the self check."""
from fractions import Fraction
from pathlib import Path


def video(path: Path, seconds=2, width=160, height=120, audio=True, shade=60, title=""):
    import av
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
                chunk.planes[0].update(bytes(chunk.planes[0].buffer_size))
                chunk.sample_rate, chunk.pts, chunk.time_base = 8000, position, Fraction(1, 8000)
                container.mux(sound.encode(chunk))
                position += 1024
            container.mux(sound.encode())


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
