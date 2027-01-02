"""Every file gets a proper name: hash and one-word names, sites in names, copies, webinar labels."""
import os
import shutil
import unittest
from pathlib import Path
from unittest import mock

from PySide6.QtCore import Qt

from tests.base import Temporary, Windowed, application

from core import actions, content, dupes, expand, facts, folders, i18n, models, names, samples, scan, typos  # noqa: E402
from core.journal import Journal  # noqa: E402
from tests.test_read import FakeReader, lines  # noqa: E402

REAL_MODELS = models.folder()


def drawing_font(size: int):
    """A named font with Russian letters: the computer's default one can be decorative and unreadable."""
    from PySide6.QtGui import QFont
    font = QFont()
    font.setFamilies(["Arial", "Liberation Sans", "DejaVu Sans"])
    font.setPixelSize(size)
    return font


def russian_pdf(path: Path, heading: str, body: str = "Это обычный русский текст внутри книги о здоровье."):
    """A PDF with a large heading and plain Russian text, drawn with an embedded font."""
    from PySide6.QtCore import QMarginsF, QRectF, Qt
    from PySide6.QtGui import QPageSize, QPainter, QPdfWriter
    application()
    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(0, 0, 0, 0))
    writer.setResolution(72)
    painter = QPainter(writer)
    painter.setFont(drawing_font(30))
    painter.drawText(QRectF(40, 60, 520, 120), Qt.TextFlag.TextWordWrap, heading)
    painter.setFont(drawing_font(12))
    painter.drawText(QRectF(40, 220, 520, 400), Qt.TextFlag.TextWordWrap, body)
    painter.end()


def picture_pdf(path: Path, heading: str):
    """A scanned page: only a picture of the words, no text inside the file."""
    from PySide6.QtCore import QMarginsF, QRect, Qt
    from PySide6.QtGui import QColor, QImage, QPageSize, QPainter, QPdfWriter
    application()
    image = QImage(1200, 1700, QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    painter = QPainter(image)
    painter.setPen(QColor("black"))
    painter.setFont(drawing_font(80))
    painter.drawText(QRect(80, 300, 1040, 400), Qt.TextFlag.TextWordWrap, heading)
    painter.end()
    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(0, 0, 0, 0))
    painter = QPainter(writer)
    painter.drawImage(painter.viewport(), image)
    painter.end()


class NamesFromInside(Temporary):
    def item(self, name, known=None):
        path = self.root / name
        stat = path.stat()
        item = scan.Item(path, stat.st_size, stat.st_mtime, stat.st_ctime, scan.kind_of(path))
        scan.propose(item, known or {})
        return item

    def test_hash_and_one_word_names_take_the_heading_of_the_page(self):
        for name in ("0f8b1c2d3e4f5a6b7c8d9e0f1a2b3c4d.pdf", "wisdomx.pdf"):
            russian_pdf(self.root / name, "Дыхание и крепкий сон")
            item = self.item(name)
            self.assertEqual(item.proposed, "Дыхание и крепкий сон.pdf", name)
            self.assertTrue(item.guess)

    def test_an_english_name_of_an_english_book_stays(self):
        samples.pdf(self.root / "Anatomy.pdf", text="A book about the anatomy of movement and posture.")
        self.assertEqual(self.item("Anatomy.pdf").proposed, "Anatomy.pdf")

    def test_the_own_site_at_the_start_is_the_author(self):
        samples.pdf(self.root / "ivanovcom-beregi-svoe-serdce.pdf")
        item = self.item("ivanovcom-beregi-svoe-serdce.pdf")
        self.assertEqual(item.proposed, "Иванов - Береги свое сердце.pdf")

    def test_the_speaker_of_a_webinar_label(self):
        self.assertEqual(names.speaker_in_label("запись вебинара Светланы Крыловой от 10.04.mp4"), "Светлана Крылова")
        self.assertEqual(names.speaker_in_label("Вебинар Андрея Петрова"), "Андрей Петров")
        self.assertEqual(names.speaker_in_label("Лекция Мария Крылова"), "Мария Крылова")
        self.assertEqual(names.speaker_in_label("Вебинар Здоровой Спины"), "")

    def test_a_webinar_label_keeps_its_speaker_over_the_screen(self):
        samples.video(self.root / "запись вебинара Светланы Крыловой от 10.04.mp4", seconds=1)
        item = self.item("запись вебинара Светланы Крыловой от 10.04.mp4")
        self.assertEqual(item.proposed, "Светлана Крылова. Вебинар 10.04.mp4")
        content.apply(item, content.Found("Мягкая растяжка", "Ольга Петрова", "screen"), lambda name: False)
        self.assertEqual(item.proposed, "Светлана Крылова. Мягкая растяжка.mp4")

    def test_the_first_name_leaves_the_title_with_the_surname(self):
        self.assertEqual(names.split_author_title("10.01.2026 Иван Петров Мягкая растяжка", "video",
                                                  {"петров": "Петров"}), ("Петров", "10.01.2026 Мягкая растяжка"))

    def test_which_videos_are_read(self):
        for name in ("lesson-original-cut.mp4", "recordbackexercise1.mp4", "Мария Крылова (2026.01.02 10 00).mp4",
                     "webinar 2846281.mp4"):
            samples.video(self.root / name, seconds=1)
            self.assertTrue(content.wants_reading(self.item(name)), name)
        samples.video(self.root / "Мягкая растяжка по утрам.mp4", seconds=1)
        self.assertFalse(content.wants_reading(self.item("Мягкая растяжка по утрам.mp4")))

    def test_noise_is_not_a_person(self):
        self.assertEqual(content.person_in("Ольга Bopqsvens"), "")
        self.assertEqual(content.person_in("Ольга Крылова"), "Ольга Крылова")

    def test_a_title_cut_after_a_preposition_goes_on_below(self):
        shown = lines(("Подарок: восстановление по", 0.09, 0.3), ("утренней системе", 0.05, 0.45))
        self.assertEqual(content.from_screen(shown, {})[0], "Подарок: восстановление по утренней системе")
        self.assertEqual(content.from_screen(lines(("Дыхание и сон для", 0.09, 0.3)), {})[0], "Дыхание и сон")

    def test_waiting_screens_adverts_and_cut_sentences_are_no_titles(self):
        for text in ("Трансляция скоро начнется", "Вебинар скоро начнётся!", "Мы начнем через пять минут",
                     "Вы получите простые упражнения, чтобы", "Бонус тем, кто останется %",
                     "Скидка только сегодня", "Спасибо за внимание", "Как сделать так, чтобы", "Всё о том, что я"):
            self.assertEqual(content.from_screen(lines((text, 0.09, 0.3)), {})[0], "", text)
            self.assertEqual(content.title_from(text), "", text)

    def test_signs_from_the_picture_never_reach_the_name(self):
        self.assertEqual(content.title_from("| Здоровые суставы % @ ~ ы"), "Здоровые суставы")
        self.assertEqual(content.title_from("Омега-3 и витамин D: 100% пользы"), "Омега-3 и витамин D: 100% пользы")

    def test_the_title_slide_after_the_waiting_screen_is_found(self):
        reader = FakeReader()
        reader.screens["a.mp4"] = lines(("Трансляция скоро начнется", 0.09, 0.4))
        reader.later["a.mp4"] = lines(("Здоровые суставы без боли", 0.09, 0.3), ("Спикер: Мария Крылова", 0.04, 0.6))
        found = content.read(self.root / "a.mp4", 3600.0, reader, {})
        self.assertEqual((found.title, found.author), ("Здоровые суставы без боли", "Мария Крылова"))

    def test_the_announced_topic_wins_over_a_slide_that_names_nobody(self):
        reader = FakeReader()
        reader.screens["a.mp4"] = lines(("Упражнение для шеи", 0.09, 0.4))
        reader.spoken["a.mp4"] = "Тема вебинара: здоровые суставы без боли. Меня зовут Мария Крылова."
        found = content.read(self.root / "a.mp4", 3600.0, reader, {})
        self.assertEqual((found.title, found.source), ("Здоровые суставы без боли", "speech"))

    def test_with_nothing_but_adverts_the_name_stays(self):
        reader = FakeReader()
        reader.screens["a.mp4"] = lines(("Бонус тем, кто останется %", 0.09, 0.4))
        self.assertEqual(content.read(self.root / "a.mp4", 3600.0, reader, {}).title, "")

    def test_the_further_pictures_are_other_moments(self):
        first, later = content.moments_of(3600.0), content.moments_of(3600.0, more=True)
        self.assertFalse(set(first) & set(later))
        self.assertIn(600.0, later)
        self.assertEqual(content.moments_of(2.0, more=True), [0.2, 0.3, 0.7, 1.3])

    def test_when_no_topic_is_said_the_frequent_words_are_taken(self):
        speech = ("Сердцу нужен отдых. Давление и сердце связаны. Если давление растёт, сердце устаёт. "
                  "Крапива помогает. Заваривайте крапиву, крапива мягко снижает давление.")
        words = content.frequent_words(speech)
        self.assertIn("крапив", words.lower())
        self.assertIn("давлени", words.lower())
        reader = FakeReader()
        reader.spoken["a.mp4"] = speech
        found = content.read(self.root / "a.mp4", 30.0, reader, {})
        self.assertEqual((found.source, found.title), ("words", words))
        self.assertEqual(content.frequent_words("добрый вечер меня слышно напишите в чат"), "")

    def test_a_scanned_page_waits_for_reading(self):
        picture_pdf(self.root / "0f8b1c2d3e4f5a6b7c8d9e0f1a2b3c4d.pdf", "Здоровая спина")
        item = self.item("0f8b1c2d3e4f5a6b7c8d9e0f1a2b3c4d.pdf")
        self.assertTrue(content.wants_reading(item))
        self.assertEqual(item.note, "ещё не прочитано")


class Subfolders(Windowed):
    def setUp(self):
        super().setUp()
        self.inner = self.downloads / "Уроки" / "Весна"
        self.inner.mkdir(parents=True)
        russian_pdf(self.inner / ("3" * 32 + ".pdf"), "Дыхание и крепкий сон")
        russian_pdf(self.inner / "wisdomx.pdf", "Дыхание и крепкий сон")

    def shown(self):
        return {r[0].replace(os.sep, "/"): r[1] for r in self.rows(self.window.rename_table)}

    def test_files_inside_are_named_where_they_lie(self):
        self.scan(ticks=False)
        shown = self.shown()
        offered = {shown["Уроки/Весна/" + "3" * 32 + ".pdf"], shown["Уроки/Весна/wisdomx.pdf"]}
        self.assertEqual(offered, {"Дыхание и крепкий сон.pdf", "Дыхание и крепкий сон (2).pdf"})
        for name in ("3" * 32, "wisdomx"):
            self.tick(self.window.rename_table, name)
        self.window.do_rename()
        self.assertEqual({p.name for p in self.inner.iterdir()}, offered, "renamed in its own folder")
        self.assertEqual(self.window.rename_table.checked(), [])
        table = self.window.move_table
        self.assertFalse([r for r in self.rows(table) if "Дыхание и крепкий" in r[0]], "nothing leaves its folder")

    def test_hidden_and_system_folders_are_left_alone(self):
        for folder in (".cache", "$RECYCLE.BIN", "System Volume Information"):
            (self.downloads / folder).mkdir()
            samples.video(self.downloads / folder / "videoplayback.mp4", seconds=1)
        self.scan(ticks=False)
        self.assertFalse([name for name in self.shown() if "videoplayback" in name])

    def tick(self, table, part):
        line = next(n for n, cells in enumerate(self.rows(table)) if part in cells[0])
        table.item(line, 0).setCheckState(Qt.CheckState.Checked)

    def test_a_number_at_the_start_stays(self):
        self.assertEqual(names.keep_number("02 intro", "Дыхание.mp4"), "02 - Дыхание.mp4")
        self.assertEqual(names.keep_number("2026.01.02", "Дыхание.mp4"), "Дыхание.mp4")


class TheReadButton(Windowed):
    def setUp(self):
        super().setUp()
        for name, shade in (("videoplayback.mp4", 40), ("videoplayback (2).mp4", 80), ("Мягкая растяжка.mp4", 120)):
            samples.video(self.downloads / name, seconds=1, shade=shade)
        self.reader = FakeReader()
        self.reader.screens["videoplayback.mp4"] = lines(("Здоровая спина без боли", 0.09, 0.3))
        self.window.reader = self.reader

    def row(self, name):
        return next(r for r in self.rows(self.window.rename_table) if r[0] == name)

    def tick(self, name):
        line = [r[0] for r in self.rows(self.window.rename_table)].index(name)
        self.window.rename_table.item(line, 0).setCheckState(Qt.CheckState.Checked)

    def read(self):
        self.window.read_videos()
        self.wait()

    def test_download_names_are_read(self):
        self.assertFalse(self.window.read_button.isEnabled())
        self.scan(ticks=False)
        self.assertEqual(self.row("videoplayback (2).mp4")[1:], ["", "not read yet"])
        self.read()
        self.assertEqual(self.row("videoplayback.mp4")[1], "Здоровая спина без боли.mp4")
        self.assertEqual(self.row("videoplayback (2).mp4")[1:], ["", "no title found in the file"])
        self.assertTrue(self.window.read_button.isEnabled(), "never greyed out over a list of files")
        asked = len(self.reader.asked)
        self.read()  # nothing new: it says what to do
        self.assertEqual(len(self.reader.asked), asked)
        self.assertIn("Tick", self.window.status.text())

    def test_a_ticked_file_is_read_again_and_keeps_no_tick(self):
        self.scan(ticks=False)
        self.read()
        self.reader.screens["videoplayback (2).mp4"] = lines(("Крепкий сон без лекарств", 0.09, 0.3))
        self.tick("videoplayback (2).mp4")
        self.assertIn("(1)", self.window.read_button.text())
        self.assertEqual(self.window.read_button.objectName(), "primary", "the button lights up")
        self.assertFalse(self.window.rename_button.isEnabled(), "the same name is not a rename")
        self.tick("Мягкая растяжка.mp4")
        self.assertIn("(2)", self.window.read_button.text())
        self.window._show_again()
        self.assertTrue(self.ticked(self.window.rename_table, "Мягкая растяжка.mp4"))
        self.read()
        self.assertEqual(self.row("videoplayback (2).mp4")[1], "Крепкий сон без лекарств.mp4")
        self.assertEqual(self.window.rename_table.checked(), [])


@unittest.skipIf(any(not path.is_file() for _, path, _ in models.wanted(speech=False)),
                 "the text recognition files are not downloaded")
class RealScannedPage(Temporary):
    def test_the_title_is_read_from_the_picture(self):
        picture_pdf(self.root / "scan.pdf", "Здоровая спина без боли")
        with mock.patch.dict(os.environ, {"DOWNLOADS_CLEANER_MODELS": str(REAL_MODELS)}):
            found = content.read(self.root / "scan.pdf", 0.0, content.Reader(), {})
        self.assertEqual((found.source, found.title), ("page", "Здоровая спина без боли"))


class CopiesGetNames(Windowed):
    HASH = "0f8b1c2d3e4f5a6b7c8d9e0f1a2b3c4d.pdf"

    def setUp(self):
        super().setUp()
        russian_pdf(self.downloads / "Анна Бонина - Дыхание.pdf", "Дыхание")
        shutil.copy2(self.downloads / "Анна Бонина - Дыхание.pdf", self.downloads / self.HASH)

    def row(self, name):
        return next(r for r in self.rows(self.window.rename_table) if r[0] == name)

    def tick(self, table, name):
        line = next(n for n, cells in enumerate(self.rows(table)) if cells[0].startswith(name))
        table.item(line, 0).setCheckState(Qt.CheckState.Checked)

    def test_a_copy_is_named_renamed_and_still_deletable(self):
        self.scan(ticks=False)
        shown = self.row(self.HASH)
        self.assertEqual(shown[1], "Анна Бонина - Дыхание (2).pdf")
        self.assertIn("a copy", shown[2])
        self.assertFalse(self.ticked(self.window.rename_table, self.HASH))
        self.tick(self.window.rename_table, self.HASH)
        self.window.do_rename()
        self.assertTrue((self.downloads / "Анна Бонина - Дыхание (2).pdf").exists())
        self.tick(self.window.copy_table, "Анна Бонина - Дыхание (2).pdf")
        self.delete()
        self.assertEqual(self.deleted, ["Анна Бонина - Дыхание (2).pdf"])
        self.assertTrue((self.downloads / "Анна Бонина - Дыхание.pdf").exists())

    def test_two_copies_get_two_different_names(self):
        shutil.copy2(self.downloads / self.HASH, self.downloads / ("1" * 32 + ".pdf"))
        self.scan(ticks=False)
        offered = {self.row(name)[1] for name in (self.HASH, "1" * 32 + ".pdf")}
        self.assertEqual(offered, {"Анна Бонина - Дыхание (2).pdf", "Анна Бонина - Дыхание (3).pdf"})
        self.window._show_again()
        self.assertEqual({self.row(name)[1] for name in (self.HASH, "1" * 32 + ".pdf")}, offered)

    def test_a_scan_is_read_when_the_button_is_pressed(self):
        picture_pdf(self.downloads / ("2" * 32 + ".pdf"), "x")
        reader = FakeReader()
        reader.screens["2" * 32 + ".pdf"] = lines(("Здоровая спина без боли", 0.06, 0.2))
        reader.pages = lambda path: reader.screen(path, 0)
        self.window.reader = reader
        self.scan(ticks=False)
        self.window.read_videos()
        self.wait()
        self.assertEqual(self.row("2" * 32 + ".pdf")[1:],
                         ["Здоровая спина без боли.pdf", "read from the picture of the first page, check"])


class SameRecording(Temporary):
    """Equal length proves nothing: the sound and the pictures decide."""

    def find(self):
        return dupes.find(scan.scan(self.root, [], {})[0])

    def test_one_talk_saved_twice_under_two_names(self):
        samples.video(self.root / "Объявление о занятии по осанке.mp4", seconds=20, width=640, height=480, voice=1)
        samples.video(self.root / "Осанка д.2.mp4", seconds=20, voice=1)
        removals, unclear = self.find()
        self.assertEqual([(r.remove.name, r.keep.name) for r in removals],
                         [("Объявление о занятии по осанке.mp4", "Осанка д.2.mp4")])
        self.assertEqual(removals[0].how, i18n.tr("весь звук и кадр каждую минуту"))
        self.assertEqual(removals[0].places, ())
        self.assertEqual(unclear, [])

    def test_two_talks_of_one_length_both_stay(self):
        samples.video(self.root / "Осанка.mp4", seconds=20, width=640, height=480, voice=1)
        samples.video(self.root / "Дыхание.mp4", seconds=20, voice=2)
        removals, unclear = self.find()
        self.assertEqual(removals, [])
        self.assertEqual([why for _, _, why in unclear], [i18n.tr("разные записи: звук или кадры не совпадают")])

    def test_silent_files_are_never_called_one_recording_by_their_pictures(self):
        samples.video(self.root / "Осанка.mp4", seconds=20, width=640, height=480)
        samples.video(self.root / "Дыхание.mp4", seconds=20)
        self.assertEqual(self.find()[0], [])

    def test_stray_codes_leave_the_name(self):
        samples.video(self.root / "Курс &quot;Гибкая спина&quot; занятие.mp4", seconds=1)
        item = scan.scan(self.root, [], {})[0][0]
        self.assertNotIn("quot", item.proposed)
        self.assertIn("Гибкая спина", item.proposed)


class Series(Temporary):
    """Files of one course are offered one folder, wherever the day stands in the name."""
    NAMES = ("Крепкие колени и стопы. День 1 - проверка.mp4",
             "2-й день - Крепкие колени и стопы в домашних условиях.mp4",
             "3й день - Крепкие колени и стопы.mp4")
    TITLE = "Крепкие колени и стопы"

    def items(self, names, below=""):
        (self.root / below).mkdir(parents=True, exist_ok=True)
        found = []
        for name in names:
            path = self.root / below / name
            path.write_bytes(name.encode())
            item = scan.Item(path, path.stat().st_size, 0.0, 0.0, scan.kind_of(path), below=below)
            item.proposed = name
            found.append(item)
        return found

    def test_three_days_of_one_course_get_one_folder(self):
        items = self.items(self.NAMES + ("Совсем другое занятие.mp4",))
        moves = folders.plan(self.root, items, [])
        self.assertEqual({m.item.name: m.folder for m in moves}, {name: self.TITLE for name in self.NAMES})
        self.assertTrue(all(m.new_folder and m.series for m in moves))
        for move in moves:
            self.assertTrue(actions.move(move, self.root, Journal()))
        self.assertEqual(sorted(p.name for p in (self.root / self.TITLE).iterdir()), sorted(self.NAMES))

    def test_inside_a_folder_the_course_folder_stays_inside_it(self):
        items = self.items(self.NAMES, below="Разное")
        moves = folders.plan(self.root, items, [])
        self.assertEqual({m.folder for m in moves}, {os.path.join("Разное", self.TITLE)})
        self.assertTrue(actions.move(moves[0], self.root, Journal()))
        self.assertEqual(moves[0].item.path.parent, self.root / "Разное" / self.TITLE)

    def test_a_folder_of_the_course_is_not_filled_again(self):
        self.assertEqual(folders.plan(self.root, self.items(self.NAMES, below=self.TITLE), []), [])

    def test_an_existing_folder_of_the_course_is_used(self):
        items = self.items(self.NAMES)
        (self.root / self.TITLE.lower()).mkdir()
        moves = folders.plan(self.root, items, [])
        self.assertEqual({(m.folder, m.new_folder) for m in moves}, {(self.TITLE.lower(), False)})

    def test_one_day_or_two_courses_are_no_series(self):
        one = self.items(("Крепкие колени и стопы. День 1.mp4", "Крепкие колени и стопы.mp4"))
        self.assertEqual(folders.plan(self.root, one, []), [])
        two = self.items(("Здоровый сон и отдых. День 1.mp4", "Гибкая шея и плечи. День 2.mp4"))
        self.assertEqual(folders.plan(self.root, two, []), [])

    def test_an_authors_own_folder_gets_course_folders_and_nothing_else(self):
        self.root = self.root / "Крылова"
        days = ("Крылова. Крепкие колени и стопы. д.2..mp4", "М. Крылова Крепкие колени  и стопы д.3..mp4",
                "Крепкие колени и стопы д.1 от0907.mp4")
        items = self.items(days + ("Крылова. Гибкая шея д.1.mp4",))
        for item in items:
            item.author = "Крылова" if "Крылова" in item.name else ""
        moves = folders.plan(self.root, items, [], ["Крылова"])
        self.assertEqual({m.item.name: m.folder for m in moves}, {name: "Крепкие колени и стопы" for name in days})

    def test_shortened_words_are_the_same_course(self):
        items = self.items(("Секр. крепкого сна и отдыха д.1.mp4", "Секреты крепкого сна и отдыха д.2.mp4"))
        self.assertEqual([title for title, _ in folders.series(items)], ["Секреты крепкого сна и отдыха"])

    def test_identical_files_in_folders_are_listed_and_one_always_stays(self):
        inside = self.items(("а.mp4",), below="один") + self.items(("а.mp4",), below="два") \
            + self.items(("а.mp4",), below="три")
        removals, unclear = dupes.find([], filed=inside)
        self.assertEqual(len(removals), 2)
        self.assertEqual(len({id(r.keep) for r in removals}), 1)
        self.assertNotIn(id(removals[0].keep), {id(r.remove) for r in removals})
        self.assertEqual(unclear, [])

    def test_part_and_lesson_numbers_count_too(self):
        items = self.items(("Гибкая шея и плечи, часть 1.pdf", "Гибкая шея и плечи. 2 часть.pdf"))
        self.assertEqual([title for title, members in folders.series(items) if len(members) == 2],
                         ["Гибкая шея и плечи"])


class FullNames(Temporary):
    """Hand-shortened and misspelt names are written out when something in the folder confirms the words."""

    def items(self, *names_):
        found = []
        for name in names_:
            item = scan.Item(self.root / name, 1, 0.0, 0.0, "video")
            item.proposed = name
            found.append(item)
        typos.fix(found)
        expand.fix(found)
        return found

    def proposed(self, *names_):
        return [item.proposed for item in self.items(*names_)]

    def test_shortened_words_take_the_spelling_of_the_other_names(self):
        self.assertEqual(
            self.proposed("Безоасное очищение орг-ма д1.mp4", "Безопасное очищение организма д.2..mp4"),
            ["Безопасное очищение организма. День 1.mp4", "Безопасное очищение организма. День 2.mp4"])

    def test_a_typo_is_corrected(self):
        self.assertEqual(self.proposed("Дигностика суставов.mp4"), ["Диагностика суставов.mp4"])

    def test_a_cut_word_that_nothing_confirms_is_pointed_out_and_left(self):
        item = self.items("Гибк. перезагр спины.mp4")[0]
        self.assertEqual(item.proposed, "Гибк. перезагр спины.mp4")
        self.assertIn("перезагр", item.note)
        self.assertTrue(item.needs_reading)

    def test_the_file_itself_can_confirm_the_words(self):
        item = self.items("Мягкая перезагр спины д.3.mp4")[0]
        content.apply(item, content.Found("Другое", "", "screen", "Мягкая перезагрузка спины за неделю"),
                      lambda name: False)
        self.assertEqual(item.proposed, "Мягкая перезагрузка спины. День 3.mp4")

    def test_a_vitamin_is_not_a_day(self):
        self.assertEqual(self.proposed("Витамин D3 и сон.mp4"), ["Витамин D3 и сон.mp4"])
        self.assertEqual(self.proposed("Гибкость D1.mp4", "Гибкость D2.mp4"),
                         ["Гибкость. День 1.mp4", "Гибкость. День 2.mp4"])

    def test_the_days_of_one_course_get_one_name(self):
        items = []
        for name in ("Крылова 5секрет. крепк. сна и отдыха. д.2..mp4", "Крылова 5 секрет. крепкоо сна и отдыха. д.3.mp4",
                     "Крылова 5 секрет . крепк. сна и отдыха. д.4..mp4",
                     "Крылова 5 секретов крепкого сна и спокойного отдыха.mp4"):
            item = scan.Item(self.root / name, 1, 0.0, 0.0, "video")
            scan.propose(item, {"крылова": "Крылова"})
            items.append(item)
        typos.fix(items)
        expand.fix(items)
        folders.unify(self.root, items)
        self.assertEqual([item.proposed for item in items[:3]],
                         [f"Крылова. 5 секретов крепкого сна и отдыха. День {day}.mp4" for day in (2, 3, 4)])
        self.assertNotIn("День", items[3].proposed)  # maybe another course: only pointed out
        self.assertIn("крепкого сна и отдыха", items[3].note)


class KeptBetweenRuns(Temporary):
    def test_a_second_run_does_not_compare_again(self):
        samples.video(self.root / "Осанка долгая запись.mp4", seconds=20, width=640, height=480, voice=1)
        samples.video(self.root / "Осанка д.2.mp4", seconds=20, voice=1)
        first = dupes.find(scan.scan(self.root, [], {})[0])[0]
        with mock.patch("core.compare.compare", side_effect=AssertionError("compared again")):
            again = dupes.find(scan.scan(self.root, [], {})[0])[0]
        self.assertEqual([r.remove.name for r in again], [r.remove.name for r in first])
        self.assertTrue(facts.Facts().data)

    def test_recordings_in_folders_are_compared_and_offered_with_the_better_one_kept(self):
        found = []
        for folder, size in (("один", 160), ("два", 640)):
            (self.root / folder).mkdir()
            path = self.root / folder / f"Запись {size}.mp4"
            samples.video(path, seconds=20, width=size, height=480 if size == 640 else 120, voice=1)
            stat = path.stat()
            found.append(scan.Item(path, stat.st_size, stat.st_mtime, 0.0, "video", below=folder))
        removals, unclear = dupes.find([], filed=found)
        self.assertEqual([(r.remove.name, r.keep.name) for r in removals], [("Запись 640.mp4", "Запись 160.mp4")])
        self.assertEqual(unclear, [])


if __name__ == "__main__":
    unittest.main()
