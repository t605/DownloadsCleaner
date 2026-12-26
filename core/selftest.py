"""Checks that the built program has everything it needs: the window, video and PDF libraries."""
import os
import sys
import tempfile
from pathlib import Path

from . import meta, samples
from .recycle import to_recycle_bin


def run():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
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
            assert meta.pdf_info(folder / "a.pdf")["author"] == "Ivan Petrov", "PDF library does not work"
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
