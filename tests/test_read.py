"""Reading names from the videos themselves. The recognition is replaced by made-up answers, except
for one test that reads a drawn title slide with the real text recognition (where its files are present)."""
import hashlib
import io
import os
import unittest
from pathlib import Path
from unittest import mock

from tests.base import Temporary, Windowed, application, dispose

from core import cancel, content, dupes, models, samples, scan  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402

# looked up before a test points the program's data at an empty folder
REAL_MODELS = models.folder()


def lines(*rows, picture=0):
    """rows: (text, height, top)"""
    return [content.Line(text, height, top, 95, picture) for text, height, top in rows]


SLIDE = (("Здоровая спина без боли", 0.09, 0.3), ("и упражнения для шеи", 0.075, 0.41),
         ("Спикер: Мария Крылова", 0.045, 0.6), ("zoom.us чат участников 24", 0.12, 0.9))


class FromTheScreen(unittest.TestCase):
    def test_title_and_speaker(self):
        self.assertEqual(content.from_screen(lines(*SLIDE), {}),
                         ("Здоровая спина без боли и упражнения для шеи", "Мария Крылова"))

    def test_small_text_is_not_a_title(self):
        self.assertEqual(content.from_screen(lines(("обычные слова внизу экрана", 0.02, 0.9)), {}), ("", ""))

    def test_noise_from_the_picture_is_not_a_title(self):
        for noise in ("ПШЩ вкрмн || сл", "шщ ъы аю ег оо", "Il1| __ rn vv"):
            self.assertEqual(content.from_screen(lines((noise, 0.09, 0.3)), {})[0], "", noise)

    def test_known_author_wins(self):
        title, author = content.from_screen(lines(("Дыхание и осанка", 0.09, 0.3), ("Крылова", 0.04, 0.6)),
                                            {"крылова": "Крылова"})
        self.assertEqual((title, author), ("Дыхание и осанка", "Крылова"))


class FromSpeech(unittest.TestCase):
    def test_topic_and_name(self):
        text = ("Всем привет, меня зовут Анна Бонина. Тема нашего вебинара сегодня: как наладить сон без таблеток. "
                "Начинаем.")
        self.assertEqual(content.from_speech(text, {}), ("Как наладить сон без таблеток", "Анна Бонина"))
        self.assertEqual(content.from_speech("Сегодня мы поговорим о здоровой осанке у детей.", {})[0],
                         "О здоровой осанке у детей")

    def test_ordinary_talk_gives_nothing(self):
        self.assertEqual(content.from_speech("Так, меня хорошо слышно? Напишите в чат. Это важно.", {}), ("", ""))


class FakeReader:
    def __init__(self, download=False):
        self.download_needed, self.downloaded = download, False
        self.screens, self.later, self.spoken, self.asked = {}, {}, {}, []

    def needs_download(self):
        return self.download_needed

    def download(self, progress=None):
        self.downloaded, self.download_needed = True, False

    def screen(self, path, duration, more=False):
        if more:
            return self.later.get(Path(path).name, [])
        self.asked.append(Path(path).name)
        return self.screens.get(Path(path).name, [])

    def speech(self, path, start, seconds):
        return self.spoken.get(Path(path).name, "")


class InTheWindow(Windowed):
    def setUp(self):
        super().setUp()
        for number, name in enumerate(("webinar 2846281.mp4", "Вебинар 26.12.mp4", "webinar 555777.mp4")):
            samples.video(self.downloads / name, seconds=2, shade=130 + number * 20)
        self.reader = FakeReader()
        self.reader.screens["webinar 2846281.mp4"] = lines(*SLIDE)
        self.reader.spoken["Вебинар 26.12.mp4"] = "Тема вебинара: мягкая растяжка по утрам. Начинаем."
        self.window.reader = self.reader

    def read(self):
        self.window.read_videos()
        self.wait()

    def row(self, name):
        return next(r for r in self.rows(self.window.rename_table) if r[0] == name)

    def test_names_come_from_the_video_and_wait_for_a_tick(self):
        self.scan(ticks=False)
        self.assertTrue(self.window.read_button.isEnabled())
        self.read()
        self.assertEqual(self.row("webinar 2846281.mp4")[1:],
                         ["Мария Крылова. Здоровая спина без боли и упражнения для шеи.mp4",
                          "from the video (text on screen), check"])
        self.assertEqual(self.row("Вебинар 26.12.mp4")[1:],
                         ["Мягкая растяжка по утрам.mp4", "from the video (speech), check"])
        self.assertEqual(self.row("webinar 555777.mp4")[1:], ["", "no title found in the file"])
        for name in ("webinar 2846281.mp4", "Вебинар 26.12.mp4", "webinar 555777.mp4"):
            self.assertFalse(self.ticked(self.window.rename_table, name), name)
        self.assertIn("Read from the videos", self.window.summary.toPlainText())
        self.assertIn("webinar 2846281.mp4", self.row("webinar 2846281.mp4"))
        self.assertIn("Мария Крылова", self.window.rename_table.item(
            [r[0] for r in self.rows(self.window.rename_table)].index("webinar 2846281.mp4"), 1).toolTip())
        before = self.files()
        self.window.do_rename()
        self.assertNotIn("Мягкая растяжка по утрам.mp4", self.files(), "nothing without a tick")
        self.assertEqual(len(self.files()), len(before))

    def test_ticked_suggestion_is_renamed_and_not_read_twice(self):
        self.scan(ticks=False)
        self.read()
        table = self.window.rename_table
        for line, cells in enumerate(self.rows(table)):
            if cells[0] == "Вебинар 26.12.mp4":
                table.item(line, 0).setCheckState(self.checked())
        self.window.do_rename()
        self.assertIn("Мягкая растяжка по утрам.mp4", self.files())
        asked = len(self.reader.asked)
        self.scan(ticks=False)  # what was read before is shown again without reading
        self.assertEqual(self.row("webinar 2846281.mp4")[2], "from the video (text on screen), check")
        self.read()
        self.assertEqual(len(self.reader.asked), asked)

    def test_download_is_asked_first(self):
        self.reader.download_needed = True
        self.scan(ticks=False)
        self.window.confirm = lambda text: False
        self.read()
        self.assertEqual((self.reader.downloaded, self.reader.asked), (False, []))
        self.window.confirm = lambda text: True
        self.read()
        self.assertTrue(self.reader.downloaded)
        self.assertTrue(self.reader.asked)

    def test_stop_keeps_what_was_read(self):
        self.scan(ticks=False)
        real = self.reader.screen

        def screen(path, duration):
            if self.reader.asked:
                self.window.stop()
                cancel.check()
            return real(path, duration)

        self.reader.screen = screen
        self.read()
        self.assertEqual(len(self.reader.asked), 1)
        self.assertEqual(sum(i.seen for i in self.window.items), 1)

    @staticmethod
    def checked():
        from PySide6.QtCore import Qt
        return Qt.CheckState.Checked


class WhenTheProgramOpens(Windowed):
    def setUp(self):
        super().setUp()
        samples.video(self.downloads / "webinar 2846281.mp4", seconds=2, shade=130)
        self.reader, self.questions, self.answer = FakeReader(download=True), [], True

    def opened(self):
        window = MainWindow(self.trash, reader=self.reader, confirm=self.ask, auto=True)
        window.folder_edit.setText(str(self.downloads))
        self.addCleanup(dispose, window)
        window.scan_on_open()
        self.wait(window)
        return window

    def ask(self, text):
        self.questions.append(text)
        return self.answer

    def test_names_are_there_without_pressing_anything(self):
        self.reader.screens["webinar 2846281.mp4"] = lines(*SLIDE)
        before = self.files()
        window = self.opened()
        row = next(r for r in self.rows(window.rename_table) if r[0] == "webinar 2846281.mp4")
        self.assertEqual(row[1], "Мария Крылова. Здоровая спина без боли и упражнения для шеи.mp4")
        self.assertFalse(self.ticked(window.rename_table, "webinar 2846281.mp4"))
        self.assertEqual(self.files(), before)
        self.assertEqual(len(self.questions), 1)

    def test_no_to_the_download_is_remembered(self):
        self.answer = False
        self.opened()
        window = self.opened()
        self.assertEqual((len(self.questions), self.reader.asked), (1, []))
        self.answer = True
        window.read_videos()  # the button asks again
        self.wait(window)
        self.assertTrue(self.reader.asked)


class CopiesOfFiledFiles(Temporary):
    def test_identical_to_a_file_in_a_folder(self):
        downloads = self.root / "Downloads"
        (downloads / "Крылова").mkdir(parents=True)
        samples.video(downloads / "Крылова" / "Крылова. Дыхание.mp4", seconds=2, shade=33)
        data = (downloads / "Крылова" / "Крылова. Дыхание.mp4").read_bytes()
        (downloads / "gift.mp4").write_bytes(data)
        items = scan.scan(downloads, [], {})[0]
        removals, _ = dupes.find(items, filed=list(scan.filed(downloads)))
        self.assertEqual([(r.remove.name, r.keep.path.parent.name, r.pending) for r in removals],
                         [("gift.mp4", "Крылова", True)])


class Models(Temporary):
    def test_only_a_correct_file_is_kept(self):
        target = self.root / "model.bin"

        class Answer(io.BytesIO):
            headers = {"Content-Length": "5"}

        with mock.patch("urllib.request.urlopen", lambda *a, **k: Answer(b"hello")):
            with self.assertRaises(OSError):
                models.fetch("https://example.invalid/x", target, "0" * 64)
            self.assertEqual(list(self.root.glob("model.bin*")), [])
            models.fetch("https://example.invalid/x", target, hashlib.sha256(b"hello").hexdigest())
        self.assertEqual(target.read_bytes(), b"hello")


@unittest.skipIf(models.wanted(speech=False), "the text recognition files are not downloaded")
class RealTextRecognition(Temporary):
    def setUp(self):
        super().setUp()
        there = mock.patch.dict(os.environ, {"DOWNLOADS_CLEANER_MODELS": str(REAL_MODELS)})
        there.start()
        self.addCleanup(there.stop)

    def test_drawn_title_slide(self):
        application()
        path = self.root / "slide.mp4"
        samples.slide_video(path, ["Здоровая спина без боли", "Спикер: Мария Крылова"])
        found = content.from_screen(content.Reader().screen(path, 4.0), {})
        self.assertEqual(found, ("Здоровая спина без боли", "Мария Крылова"))


if __name__ == "__main__":
    unittest.main()
