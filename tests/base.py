"""A made-up downloads folder, its own place for settings and logs, and helpers for the window."""
import os
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from core import cancel, i18n, state  # noqa: E402
from tools.make_test_folder import make  # noqa: E402
from ui import theme  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402


def snapshot(folder: Path) -> dict:
    """Every file and folder below, with size and date: equal snapshots mean nothing was touched."""
    result = {}
    for path in folder.rglob("*"):
        stat = path.stat()
        result[path.relative_to(folder).as_posix()] = None if path.is_dir() else (stat.st_size, stat.st_mtime_ns)
    return result


class Temporary(unittest.TestCase):
    """A temporary folder and separate program data. Nothing outside it is touched."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        before = os.environ.get("DOWNLOADS_CLEANER_DATA")
        os.environ["DOWNLOADS_CLEANER_DATA"] = str(self.root / "data")

        def restore():
            if before is None:
                os.environ.pop("DOWNLOADS_CLEANER_DATA", None)
            else:
                os.environ["DOWNLOADS_CLEANER_DATA"] = before
            cancel.clear()
            i18n.set_language("ru")
            state.take_damaged()

        self.addCleanup(restore)


class Windowed(Temporary):
    """Temporary folder with the sample files, and the window on top of it."""

    def setUp(self):
        super().setUp()
        make(self.root)
        self.downloads, self.disk = self.root / "Downloads", self.root / "OnKey"
        self.app = QApplication.instance() or QApplication([])
        theme.apply(self.app)
        self.deleted = []
        self.window = self.open_window()

    def trash(self, path):  # the real Recycle Bin is not used by the tests
        self.deleted.append(path.name)
        path.unlink()

    def open_window(self):
        window = MainWindow(self.trash)
        window.folder_edit.setText(str(self.downloads))
        self.addCleanup(window.close)
        return window

    def wait(self, window=None):
        window = window or self.window
        deadline = time.monotonic() + 120
        while window.busy():
            self.assertLess(time.monotonic(), deadline, "the background work never finished")
            self.app.processEvents()
            time.sleep(0.005)

    def scan(self, window=None):
        window = window or self.window
        window.start_scan()
        self.wait(window)

    def delete(self):
        self.window.do_delete()
        self.wait()

    def files(self):
        return sorted(p.relative_to(self.downloads).as_posix() for p in self.downloads.rglob("*") if p.is_file())

    def rows(self, table):
        """[[text of each cell]] without the tick column and without direction marks."""
        return [[table.item(line, column).text().replace("\u200e", "")
                 for column in range(table.offset, table.columnCount())] for line in range(table.rowCount())]

    def ticked(self, table, first_cell):
        for line, cells in enumerate(self.rows(table)):
            if cells[0].startswith(first_cell):
                return table.item(line, 0).checkState() == Qt.CheckState.Checked
        self.fail(f"no row {first_cell}")

    def item(self, name):
        return next(i for i in self.window.items if i.name == name)

    def typed(self, name, text):
        self.window.edit_name(self.item(name), text)
        self.app.processEvents()
