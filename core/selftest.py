"""Checks that the built program has everything it needs: the window, video and PDF libraries."""
import os
import sys
import tempfile
from pathlib import Path

from . import clips, compare, meta, samples, translit
from .recycle import to_recycle_bin


def compare_copies(folder: Path):
    """Two encodings of one talk are compared from start to end, and a piece is cut out for a player."""
    from .scan import Item

    items = []
    for name, width, height in (("full.mp4", 320, 240), ("small.mp4", 160, 120)):
        path = folder / name
        samples.video(path, seconds=30, width=width, height=height, voice=1)
        stat = path.stat()
        item = Item(path, stat.st_size, stat.st_mtime, stat.st_ctime, "video")
        item.cache["video"] = meta.video_info(path)
        items.append(item)
    result = compare.compare(items[0], items[1])
    assert (result.status, result.places) == ("same", []), f"comparing recordings does not work: {result}"
    assert meta.video_info(clips.cut(items[0].path, 20, 25, "check"))["duration"] > 5, "cannot cut a piece"


def read_video(folder: Path):
    """Downloads the models and reads a made-up title slide (and speech.wav, if given) for real."""
    import time

    from . import content, models
    started = time.monotonic()
    models.download()
    downloaded = time.monotonic()
    reader = content.Reader()
    samples.slide_video(folder / "slide.mp4", ["Здоровая спина без боли", "Спикер: Мария Крылова"])
    found = content.from_screen(reader.screen(folder / "slide.mp4", 4.0), {})
    assert found[0] == "Здоровая спина без боли" and found[1] == "Мария Крылова", f"text recognition: {found}"
    read = time.monotonic()
    spoken = os.environ.get("DOWNLOADS_CLEANER_SPEECH_SAMPLE")
    heard = ""
    if spoken:
        samples.sound_video(Path(spoken), folder / "talk.mp4")
        heard = reader.speech(folder / "talk.mp4", 0, 60)
    listened = time.monotonic()
    report = os.environ.get("DOWNLOADS_CLEANER_REPORT")
    if report:
        Path(report).write_text(
            f"models downloaded in {downloaded - started:.0f} s\n"
            f"pictures read in {read - downloaded:.1f} s\n"
            f"sound read in {listened - read:.1f} s: {heard!r}\n", encoding="utf-8")


def run():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if sys.platform == "win32":  # the window-less mode brings no fonts of its own
        os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
    from PySide6.QtWidgets import QApplication

    from ui import theme
    from ui.main_window import MainWindow

    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        previous = os.environ.get("DOWNLOADS_CLEANER_DATA")
        os.environ["DOWNLOADS_CLEANER_DATA"] = str(folder / "data")
        try:
            samples.video(folder / "a.mp4", seconds=1)
            samples.pdf(folder / "a.pdf", author="Ivan Petrov", title="Test")
            info = meta.video_info(folder / "a.mp4")
            assert info["width"] and info["audio"], "video library does not work"
            assert meta.stream_hash(folder / "a.mp4"), "cannot read video streams"
            compare_copies(folder)
            assert meta.pdf_info(folder / "a.pdf")["author"] == "Ivan Petrov", "PDF library does not work"
            import ctranslate2  # reading videos: the engines must be inside the built program
            import faster_whisper
            import tesserocr
            assert ctranslate2.__version__ and faster_whisper.__version__ and tesserocr.tesseract_version()
            from . import content  # a scanned page must be drawn inside the built program
            assert list(content.page_pictures(folder / "a.pdf")), "cannot draw a PDF page"
            assert translit.russian_title("dyhanie i son")[0] == "Дыхание и сон", "the Russian word list is missing"
            if "--with-models" in sys.argv:
                read_video(folder)
            if sys.platform == "win32":  # deleting must really go through the Recycle Bin call
                (folder / "selftest-recycle.txt").write_text("test", encoding="utf-8")
                to_recycle_bin(folder / "selftest-recycle.txt")
            app = QApplication.instance() or QApplication([])
            theme.apply(app)
            MainWindow().close()
        finally:
            if previous is None:
                del os.environ["DOWNLOADS_CLEANER_DATA"]
            else:
                os.environ["DOWNLOADS_CLEANER_DATA"] = previous
