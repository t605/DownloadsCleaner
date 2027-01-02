"""A made-up downloads folder, its own place for settings and logs, and helpers for the window."""
import os
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.name == "nt":  # the window-less mode brings no fonts of its own
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6.QtCore import QEvent, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from shiboken6 import isValid  # noqa: E402

from core import cancel, i18n, state  # noqa: E402
from tools.make_test_folder import make  # noqa: E402
from ui import theme  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402


def application() -> QApplication:
    """One application for all tests, with the look applied once: applying it again restyles
    every window that still exists."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
        theme.apply(app)
    return app


def dispose(window):
    """Destroys a window. Closing only hides it, and hidden windows make every later test slower."""
    if not isValid(window):
        return
    if window.worker:  # a failed test may leave work running
        window.stop()
        window.worker.wait()
    window.close()
    window.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def tick_sure(window):
    """Ticks what a person would: the rows the program is sure about. The program ticks nothing
    itself, so a test of the buttons has to do it."""
    for table in (window.rename_table, window.copy_table, window.move_table, window.lost_table,
                  window.disk_table):
        for line, key in enumerate(table._keys):
            item = getattr(key, "item", None)
            unsure = table is window.rename_table and key.guess or table is window.move_table and \
                item is not None and (item.guess or item.proposed != item.name)
            if table._selectable[line] and not unsure:
                table.item(line, 0).setCheckState(Qt.CheckState.Checked)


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
        self.app = application()
        self.deleted = []
        self.window = self.open_window()

    def trash(self, path):  # the real Recycle Bin is not used by the tests
        self.deleted.append(path.name)
        path.unlink()

    def open_window(self):
        window = MainWindow(self.trash, review=lambda removals: removals,  # the list is accepted as it is
                            opener=lambda path: None)
        window.folder_edit.setText(str(self.downloads))
        self.addCleanup(dispose, window)
        return window

    def wait(self, window=None):
        window = window or self.window
        deadline = time.monotonic() + 120
        while window.busy():
            self.assertLess(time.monotonic(), deadline, "the background work never finished")
            self.app.processEvents()
            time.sleep(0.005)

    def scan(self, window=None, ticks=True):
        """ticks: then tick what a person would: the rows the program is sure about. Nothing is ticked
        by the program itself, so a test of the buttons has to do it."""
        window = window or self.window
        window.start_scan()
        self.wait(window)
        if ticks:
            self.tick_sure(window)

    def tick_sure(self, window=None):
        tick_sure(window or self.window)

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
