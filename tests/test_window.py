"""The whole way through the window, on a made-up folder."""
import ast
import os
import re
import tempfile
import threading
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402

from core import i18n  # noqa: E402
from tests.base import application, dispose, tick_sure  # noqa: E402
from tools.make_test_folder import make  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402


class Window(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        os.environ["DOWNLOADS_CLEANER_DATA"] = str(self.root / "data")
        make(self.root)
        self.downloads = self.root / "Downloads"
        self.app = application()
        self.deleted = []

        def trash(path):
            self.deleted.append(path.name)
            path.unlink()

        self.window = MainWindow(trash, review=lambda removals: removals)
        self.window.folder_edit.setText(str(self.downloads))

    def tearDown(self):
        dispose(self.window)
        os.environ.pop("DOWNLOADS_CLEANER_DATA")
        i18n.set_language("ru")
        self.temp.cleanup()

    def wait(self):
        while self.window.busy():
            self.app.processEvents()

    def files(self):
        return sorted(p.relative_to(self.downloads).as_posix() for p in self.downloads.rglob("*") if p.is_file())

    def test_full_run(self):
        window = self.window
        before = self.files()
        window.start_scan()
        self.wait()
        self.assertEqual(self.files(), before, "a scan must not change anything")
        tick_sure(window)
        window.do_delete()
        self.wait()
        self.assertEqual(sorted(self.deleted), sorted(["Картавенко. Плечи (1).mp4", "Луганский. Спина 720p.mp4",
                                                       "Арсенян колено запись.mp4"]))
        tick_sure(window)
        window.do_rename()
        self.assertIn("Иван Петров - Анатомия движения.pdf", self.files())
        self.assertIn("Луганский. Спина.mp4", self.files())
        tick_sure(window)
        window.do_move()
        files = self.files()
        for expected in ("Луганский/Луганский. Спина.mp4", "Петров/Иван Петров - Анатомия движения.pdf",
                         "Маматов/Маматов - Курс массажа/урок 1.mp4", "Маматов/Маматов. Стопы.mp4"):
            self.assertIn(expected, files)
        self.assertIn("a81f3c9e0b7d4456.mp4", files, "no-author files wait for their own button")
        tick_sure(window)
        window.do_no_author("video")
        self.assertIn("Под вопросом/a81f3c9e0b7d4456.mp4", self.files())
        self.assertIn("Чек-лист утро.pdf", self.files())
        tick_sure(window)
        window.do_no_author("pdf")
        self.assertIn("Книги для сортировки/Чек-лист утро.pdf", self.files())
        summary = window.summary.toPlainText()
        self.assertIn("Moved to the Recycle Bin: 3", summary)
        self.assertTrue(window.journal.path.exists())

    def test_results_arrive_in_the_window_thread(self):
        threads = []
        self.window._start(lambda progress: 1, lambda _: threads.append(threading.current_thread()))
        self.wait()
        self.assertEqual(threads, [threading.main_thread()])

    def test_typed_name_is_used(self):
        window = self.window
        window.start_scan()
        self.wait()
        item = next(i for i in window.items if i.name == "a81f3c9e0b7d4456.mp4")
        window.edit_name(item, "Вейд. Растяжка: вечер")
        self.app.processEvents()
        self.assertEqual((item.proposed, item.author), ("Вейд. Растяжка - вечер.mp4", "Вейд"))
        window.do_rename()
        self.assertIn("Вейд. Растяжка - вечер.mp4", self.files())

    def test_disk_mode(self):
        window = self.window
        window.set_mode(1)
        window.disk_edit.setText(str(self.root / "OnKey"))
        before = self.files()
        window.start_scan()
        self.wait()
        self.assertEqual(list((self.root / "OnKey").iterdir()), [])
        tick_sure(window)
        window.do_copy()
        self.wait()
        self.assertEqual(self.files(), before)
        self.assertTrue((self.root / "OnKey" / "Маматов - Курс массажа" / "урок 1.mp4").exists())

    def test_english_by_default(self):
        self.assertEqual(self.window.scan_button.text(), "Scan")

    def test_hebrew_is_right_to_left_and_works(self):
        self.window.choose_language("he")
        window = MainWindow(self.window.trash)
        window.folder_edit.setText(str(self.downloads))
        self.assertEqual(window.scan_button.text(), "סריקה")
        self.assertEqual(window.layoutDirection(), Qt.LayoutDirection.RightToLeft)
        window.start_scan()
        while window.busy():
            self.app.processEvents()
        item = next(i for i in window.items if i.name == "a81f3c9e0b7d4456.mp4")
        window.edit_name(item, "Рид. Растяжка\u200e")
        self.app.processEvents()
        window.do_rename()
        self.assertIn("Рид. Растяжка.mp4", self.files())
        dispose(window)
        self.window.choose_language("en")


class Translations(unittest.TestCase):
    def test_every_text_has_three_languages(self):
        root = Path(__file__).resolve().parent.parent
        missing = []
        for path in [root / "main.py", *root.glob("core/*.py"), *root.glob("ui/*.py")]:
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
                if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "tr":
                    missing += [c.value for c in ast.walk(node.args[0]) if isinstance(c, ast.Constant)
                                and isinstance(c.value, str) and c.value not in i18n.TABLE]
        self.assertEqual(missing, [])
        for russian, translations in i18n.TABLE.items():
            fields = set(re.findall(r"{\w+}", russian))
            for text in translations:
                self.assertEqual(set(re.findall(r"{\w+}", text)), fields, russian)


if __name__ == "__main__":
    unittest.main()
