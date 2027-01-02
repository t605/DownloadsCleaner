"""Release checks A-02 to A-13. (A-01 is the other test files; A-14 to A-16 build and install the
program itself and live in .github/workflows/tests.yml.) Made-up files only."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from tests.base import Temporary, Windowed, dispose, snapshot

from core import actions, cancel, dupes, folders, i18n, meta, names, onkey, samples, scan, state  # noqa: E402
from core.journal import Journal  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402

REPOSITORY = Path(__file__).resolve().parent.parent


class A02ScanShowsBeforeAndAfter(Windowed):
    def test_no_window_is_left_behind(self):
        dispose(self.open_window())
        self.assertEqual(sum(isinstance(w, MainWindow) for w in self.app.topLevelWidgets()), 1)

    def test_rename_table(self):
        self.scan()
        rows = {before: after for before, after, _ in self.rows(self.window.rename_table)}
        self.assertEqual(rows["download (3).pdf"], "Иван Петров - Анатомия движения.pdf")
        self.assertEqual(rows["Здоровая спина - Сергей Ли.pdf"], "Сергей Ли - Здоровая спина.pdf")
        self.assertEqual(rows["Луганский. Спина 360p.mp4"], "Луганский. Спина.mp4")

    def test_many_files_fill_quickly(self):
        for number in range(400):
            (self.downloads / f"Автор Петров - том {number}.pdf").write_bytes(b"%PDF-1.4 " + bytes(number % 250))
        self.scan()
        self.window.only_new.setChecked(True)
        self.window.only_new.setChecked(False)
        self.assertGreater(self.window.rename_table.rowCount(), 300)


class A03NothingChangesWithoutConfirm(Windowed):
    def test_scan_edit_and_close(self):
        before = snapshot(self.downloads)
        self.scan()
        self.typed("a81f3c9e0b7d4456.mp4", "Вейд. Растяжка")
        self.window.only_new.setChecked(False)
        self.window.set_mode(1)
        self.window.disk_edit.setText(str(self.disk))
        self.scan()
        self.window.close()
        self.assertEqual(snapshot(self.downloads), before)
        self.assertEqual(list(self.disk.iterdir()), [])
        self.assertEqual(self.deleted, [])


class A04Rename(Windowed):
    def test_typed_name(self):
        self.scan()
        self.typed("a81f3c9e0b7d4456.mp4", "\u202eВейд. Растяжка: вечер\u200f.mp4")
        item = self.item("a81f3c9e0b7d4456.mp4")
        self.assertEqual((item.proposed, item.author), ("Вейд. Растяжка - вечер.mp4", "Вейд"))
        self.window.do_rename()
        self.assertIn("Вейд. Растяжка - вечер.mp4", self.files())

    def test_typed_lesson_number_is_not_an_author(self):
        self.scan()
        self.typed("a81f3c9e0b7d4456.mp4", "Урок 3. Шея")
        self.assertEqual(self.item("a81f3c9e0b7d4456.mp4").author, "")
        self.window.do_rename()
        self.window.do_move()
        self.assertFalse((self.downloads / "3").exists())
        self.assertIn("Урок 3. Шея.mp4", self.files())

    def test_taken_name_is_not_overwritten(self):
        self.scan()
        before = (self.downloads / "Маматов. Стопы.mp4").read_bytes()
        self.typed("a81f3c9e0b7d4456.mp4", "Маматов. Стопы")
        self.window.do_rename()
        self.assertEqual((self.downloads / "Маматов. Стопы.mp4").read_bytes(), before)
        self.assertIn("a81f3c9e0b7d4456.mp4", self.files())

    def test_an_unknown_adjective_is_only_a_guess(self):
        samples.pdf(self.downloads / "Женская - комплекс.pdf")
        self.scan()
        self.assertTrue(self.item("Женская - комплекс.pdf").guess)


class A04WebinarNames(Windowed):
    def put(self, name):
        samples.video(self.downloads / name, seconds=1, shade=sum(name.encode()) % 256)

    def test_two_letter_surname_finds_its_folder(self):
        (self.downloads / "Сергей Ли").mkdir()
        self.put("Ли Вебинар 26.12 (2026.12.26 18 29).mp4")
        self.scan()
        item = self.item("Ли Вебинар 26.12 (2026.12.26 18 29).mp4")
        self.assertEqual((item.author, item.proposed), ("Ли", "Ли. Вебинар 26.12 (2026.12.26 18 29).mp4"))
        self.window.do_rename()
        self.tick_sure()
        self.window.do_move()
        self.assertIn("Сергей Ли/Ли. Вебинар 26.12 (2026.12.26 18 29).mp4", self.files())

    def test_the_particle_is_not_a_surname(self):
        known = {"ли": "Ли", "сергей ли": "Сергей Ли"}
        for stem in ("Стоит ли бояться", "ли вебинар", "Лимон и спина", "Ли2 запись"):
            self.assertEqual(names.split_author_title(stem, "video", known)[0], "", stem)
        self.assertEqual(names.split_author_title("Ли Можно ли бегать", "video", known), ("Ли", "Можно ли бегать"))
        self.assertEqual(names.split_author_title("Ли Вебинар", "video", {})[0], "")

    def test_number_only_webinar_waits_for_a_typed_name(self):
        self.put("webinar 2846281.mp4")
        self.scan()
        rows = {row[0]: row[1:] for row in self.rows(self.window.rename_table)}
        self.assertEqual(rows["webinar 2846281.mp4"], ["", "not read yet"])
        self.assertFalse(self.ticked(self.window.rename_table, "webinar 2846281.mp4"))
        self.typed("webinar 2846281.mp4", "Ли. Вебинар о спине")
        self.window.do_rename()
        self.assertIn("Ли. Вебинар о спине.mp4", self.files())

    def test_short_numbers_and_words_are_still_names(self):
        for stem in ("Вебинар 3", "Вебинар 26.12", "Запись о спине 2026", "Meeting 2"):
            self.assertFalse(names.is_meaningless(stem), stem)
        for stem in ("webinar 2846281", "Zoom 2026-12-26 18.29", "запись_20261226"):
            self.assertTrue(names.is_meaningless(names.clean_stem(stem)), stem)


class A05Duplicates(Windowed):
    def pair(self, left, right, seconds=9, voices=(4, 4), **kwargs):
        """One 'video' in two qualities under the two names; two voices make them two talks that look alike."""
        samples.video(self.downloads / left, seconds=seconds, shade=120, voice=voices[0], **kwargs)
        samples.video(self.downloads / right, seconds=seconds, width=640, height=480, shade=120, voice=voices[1])

    def removed_names(self):
        removals, _ = dupes.find(scan.scan(self.downloads, [], {})[0])
        return {r.remove.name for r in removals}

    def test_delete_goes_through_the_recycle_bin(self):
        self.scan()
        self.delete()
        self.assertEqual(sorted(self.deleted), sorted(["Картавенко. Плечи (1).mp4", "Луганский. Спина 720p.mp4",
                                                       "Арсенян колено запись.mp4"]))

    def test_one_letter_is_another_lesson(self):
        for number, (a, b) in enumerate((("Гимнастика левой руки", "Гимнастика правой руки"),
                                         ("История Часть I", "История Часть II"),
                                         ("Лекция А", "Лекция Б"), ("Зарядка (2)", "Зарядка"))):
            self.pair(f"{a} 360p.mp4" if "(" not in a else f"{a}.mp4",
                      f"{b} 720p.mp4" if "(" not in a else f"{b}.mp4", seconds=10 + number, voices=(10 + 2 * number, 11 + 2 * number))
        names_found = self.removed_names()
        self.assertFalse([n for n in names_found if re.search("Гимнастика|История|Лекция|Зарядка", n)], names_found)

    def test_numbers_and_symbols_tell_lessons_apart(self):
        pairs = (("Зарядка (2) 360p", "Зарядка 720p"), ("Урок (1) 360p", "Урок (2) 720p"),
                 ("Йога (2) [360p]", "Йога (3) [720p]"), ("Растяжка 🦵", "Растяжка 💪"),
                 ("Сборник 240 поз", "Сборник 360 поз"))
        for number, (small, big) in enumerate(pairs):
            self.pair(f"{small}.mp4", f"{big}.mp4", seconds=10 + number, voices=(30 + 2 * number, 31 + 2 * number))
        found = self.removed_names()
        self.assertFalse([name for name in found if re.search("Зарядка|Урок|Йога|Растяжка|Сборник", name)], found)

    def test_slightly_cut_or_holed_file_is_not_complete(self):
        path = self.downloads / "Длинное.mkv"
        samples.video(path, seconds=120, shade=10)
        whole = path.read_bytes()
        length = meta.video_info(path)["duration"]
        self.assertTrue(meta.complete(path, length))
        path.write_bytes(whole[:len(whole) * 97 // 100])
        self.assertFalse(meta.complete(path, length))
        path.write_bytes(whole[:len(whole) // 2] + bytes(len(whole) // 4) + whole[len(whole) * 3 // 4:])
        self.assertFalse(meta.complete(path, length))

    def test_short_hole_of_zeros(self):
        path = self.downloads / "Дырка.mkv"
        samples.video(path, seconds=60, width=640, height=480, shade=10)
        whole = path.read_bytes()
        length = meta.video_info(path)["duration"]
        middle = len(whole) // 2
        path.write_bytes(whole[:middle] + bytes(70_000) + whole[middle + 70_000:])
        self.assertFalse(meta.complete(path, length))

    def test_second_sound_track_keeps_both_files(self):
        import av
        self.pair("Языки 360p.mkv", "Языки 720p.mkv", seconds=14)
        big, double = self.downloads / "Языки 720p.mkv", self.root / "double.mkv"
        with av.open(str(big)) as source, av.open(str(double), "w") as target:
            streams = list(source.streams)
            copies = {s.index: target.add_stream_from_template(s) for s in streams}
            sound = next(s for s in streams if s.type == "audio")
            second = target.add_stream_from_template(sound)
            for packet in source.demux():
                if packet.dts is None:
                    continue
                if packet.stream.index == sound.index:
                    again = av.Packet(bytes(packet))
                    again.pts, again.dts, again.time_base = packet.pts, packet.dts, packet.time_base
                    again.stream = second
                    target.mux(again)
                packet.stream = copies[packet.stream.index]
                target.mux(packet)
        shutil.move(double, big)
        self.assertEqual(meta.video_info(big)["audio"], 2)
        self.assertNotIn(big.name, self.removed_names())

    def test_subtitles_keep_both_files(self):
        import av
        plain, titled = self.downloads / "Фильм.mkv", self.downloads / "Фильм с субтитрами.mkv"
        samples.video(plain, seconds=13, shade=15)
        with av.open(str(plain)) as source, av.open(str(titled), "w") as target:
            copies = {s.index: target.add_stream_from_template(s) for s in source.streams}
            target.add_attachment(name="font.ttf", mimetype="application/x-truetype-font", data=b"font")
            for packet in source.demux():
                if packet.dts is None:
                    continue
                packet.stream = copies[packet.stream.index]
                target.mux(packet)
        removals, unclear = dupes.find(scan.scan(self.downloads, [], {})[0])
        self.assertFalse([r for r in removals if r.remove.name.startswith("Фильм")])
        self.assertTrue([1 for a, b, _ in unclear if {a.name, b.name} == {plain.name, titled.name}])

    def test_stop_keeps_the_rest_of_the_files(self):
        self.scan()

        def trash(path):
            self.trash(path)
            self.window.stop()

        self.window.trash = trash
        self.delete()
        self.assertEqual(len(self.deleted), 1)
        self.assertIn("Stopped", self.window.status.text())
        self.assertFalse(self.window.busy())

    def test_cut_off_file_is_not_the_one_that_stays(self):
        self.pair("Обрыв 360p.mkv", "Обрыв 720p.mkv", seconds=12)
        self.assertIn("Обрыв 720p.mkv", self.removed_names())
        small = self.downloads / "Обрыв 360p.mkv"
        data = small.read_bytes()
        small.write_bytes(data[:len(data) * 6 // 10])
        self.assertNotIn("Обрыв 720p.mkv", self.removed_names())

    def test_playlist_called_mp4_is_not_opened(self):
        trap = self.downloads / "trap.mp4"
        trap.write_text("#EXTM3U\n#EXT-X-TARGETDURATION:9\n#EXTINF:9,\nОбрыв.ts\n#EXT-X-ENDLIST\n", encoding="utf-8")
        self.assertEqual(meta.video_info(trap)["duration"], 0.0)
        self.assertEqual(meta.stream_hash(trap), "")

    def test_exact_copy_is_read_again_before_deleting(self):
        self.scan()
        keep = self.downloads / "Картавенко. Плечи.mp4"
        stat = keep.stat()
        data = bytearray(keep.read_bytes())
        data[len(data) // 2] ^= 0xFF  # same size, same date, other content
        keep.write_bytes(bytes(data))
        os.utime(keep, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        self.delete()
        self.assertNotIn("Картавенко. Плечи (1).mp4", self.deleted)
        self.assertIn("Картавенко. Плечи (1).mp4", self.files())

    def test_kept_file_changed_after_the_scan(self):
        self.scan()
        with open(self.downloads / "Луганский. Спина 360p.mp4", "ab") as stream:
            stream.write(b"x")
        self.delete()
        self.assertNotIn("Луганский. Спина 720p.mp4", self.deleted)

    def test_unticked_stays_unticked(self):
        self.scan()
        table = self.window.copy_table
        for line, cells in enumerate(self.rows(table)):
            if cells[0].startswith("Луганский"):
                table.item(line, 0).setCheckState(self.unchecked())
        self.window.only_new.setChecked(True)
        self.window.only_new.setChecked(False)
        self.assertFalse(self.ticked(table, "Луганский"))
        self.delete()
        self.assertNotIn("Луганский. Спина 720p.mp4", self.deleted)

    @staticmethod
    def unchecked():
        from PySide6.QtCore import Qt
        return Qt.CheckState.Unchecked


class A06SortingAndExclusions(Windowed):
    def test_not_renamed_yet_is_not_moved_by_itself(self):
        self.scan()
        self.assertFalse(self.ticked(self.window.move_table, "Луганский. Спина 360p.mp4"))
        self.window.do_rename()
        self.assertFalse(self.ticked(self.window.move_table, "Луганский. Спина.mp4"), "the program ticks nothing")

    def test_copies_can_be_deleted_after_the_original_was_moved(self):
        self.scan()
        self.window.do_move()
        self.assertFalse((self.downloads / "Картавенко. Плечи.mp4").exists())
        self.delete()
        self.assertIn("Картавенко. Плечи (1).mp4", self.deleted)

    def test_keep_in_root_covers_the_author_from_inside_the_file(self):
        self.window.settings["keep_in_root"] = ["Петров"]
        self.scan()
        self.window.do_rename()
        self.window.do_move()
        self.assertIn("Иван Петров - Анатомия движения.pdf", self.files())

    def test_never_touch_covers_the_new_name(self):
        items, skipped, _ = scan.scan(self.downloads, ["Петров"], {})
        self.assertNotIn("download (3).pdf", [i.name for i in items])
        self.assertIn("download (3).pdf", skipped)

    def test_same_surname_different_people(self):
        samples.pdf(self.downloads / "Иван Крылов - Басни.pdf")
        samples.pdf(self.downloads / "Анна Крылов - Стихи.pdf")
        items, _, known = scan.scan(self.downloads, [], {})
        targets = {m.source.name: m.folder for m in folders.plan(self.downloads, items, [], (), known)}
        self.assertEqual(targets["Иван Крылов - Басни.pdf"], "Иван Крылов")
        self.assertEqual(targets["Анна Крылов - Стихи.pdf"], "Анна Крылов")
        self.assertTrue(names.conflicting("Иван Крылов", "Анна Крылов"))
        self.assertFalse(names.conflicting("И. Крылов", "Иван Крылов"))

    def test_link_to_another_folder_is_not_used(self):
        outside = self.root / "outside"
        outside.mkdir()
        link = self.downloads / "Петров"
        if sys.platform == "win32":
            import _winapi
            _winapi.CreateJunction(str(outside), str(link))
        else:
            link.symlink_to(outside, target_is_directory=True)
        self.scan()
        self.window.do_rename()
        self.window.do_move()
        self.assertEqual(list(outside.iterdir()), [])
        self.assertIn("Иван Петров - Анатомия движения.pdf", [p.name for p in self.downloads.iterdir()])


class A07Keyboard(Windowed):
    def test_scan_key_does_nothing_while_busy(self):
        self.scan()
        self.window.do_delete()
        self.window.start_scan()  # F5 in the middle of a deletion
        self.wait()
        self.assertEqual(len(self.deleted), 3)
        self.assertIsNotNone(self.window.root)


class A07DiskCopy(Windowed):
    def open_disk(self):
        self.window.set_mode(1)
        self.window.disk_edit.setText(str(self.disk))
        self.scan()

    def test_copies_and_leaves_the_source_alone(self):
        before = snapshot(self.downloads)
        (self.disk / "Чек-лист утро.pdf.dcpart").write_bytes(b"left over")
        self.open_disk()
        self.window.do_copy()
        self.wait()
        self.assertEqual(snapshot(self.downloads), before)
        self.assertTrue((self.disk / "Чек-лист утро.pdf").is_file())
        self.assertFalse(list(self.disk.rglob("*.dcpart")))

    def test_same_name_and_size_but_other_content_is_a_conflict(self):
        source = self.downloads / "Чек-лист утро.pdf"
        (self.disk / source.name).write_bytes(bytes(source.stat().st_size))
        os.utime(self.disk / source.name, (1, 1))
        tasks, _ = onkey.compare(self.downloads, self.disk, [], fs="NTFS")
        self.assertEqual({t.relative: t.status for t in tasks}[source.name], "conflict")

    def test_stop_leaves_no_half_file(self):
        tasks, _ = onkey.compare(self.downloads, self.disk, [], fs="NTFS")
        task = next(t for t in tasks if t.status == "copy")
        with self.assertRaises(cancel.Cancelled):
            onkey.copy_one(self.downloads, self.disk, task, Journal(), written=lambda count: cancel.request())
            onkey.copy_one(self.downloads, self.disk, task, Journal())
        cancel.clear()
        self.assertFalse(list(self.disk.rglob("*.dcpart")))

    def test_disk_pulled_out_before_copying(self):
        self.open_disk()
        shutil.rmtree(self.disk)
        self.window.do_copy()
        self.wait()
        self.assertFalse(self.window.busy())
        self.assertTrue(self.window.status.text())

    def test_unreadable_folder_is_reported(self):
        real = os.scandir

        def scandir(path):
            if str(path).endswith("Маматов - Курс массажа"):
                raise PermissionError(13, "locked", str(path))
            return real(path)

        unreadable = []
        with mock.patch("os.scandir", scandir):
            found = [name for name, _ in onkey.walk(self.downloads, [], unreadable)]
        self.assertEqual(unreadable, ["Маматов - Курс массажа"])
        self.assertTrue(found)


class A08OnlyNewSinceLastRun(Windowed):
    def test_second_run(self):
        self.scan()
        self.delete()
        samples.pdf(self.downloads / "Новая - Анна Бонина.pdf")
        self.scan(ticks=False)
        self.assertFalse(self.window.only_new.isChecked(), "the program ticks nothing")
        shown = [before for before, _, _ in self.rows(self.window.rename_table)]
        self.assertIn("Чек-лист утро.pdf", shown)
        self.window.only_new.setChecked(True)
        shown = [before for before, _, _ in self.rows(self.window.rename_table)]
        self.assertIn("Новая - Анна Бонина.pdf", shown)
        self.assertNotIn("Чек-лист утро.pdf", shown)
        self.assertIn("download (3).pdf", shown, "a new name still waiting must be offered again")
        self.scan(ticks=False)
        self.assertTrue(self.window.only_new.isChecked(), "the person's own tick stays")


class A09Languages(Windowed):
    def test_english_by_default_and_choice_is_saved(self):
        self.assertEqual(self.window.scan_button.text(), "Scan")
        for code, label in (("ru", "Сканировать"), ("he", "סריקה"), ("en", "Scan")):
            self.window.choose_language(code)
            window = self.open_window()
            self.assertEqual(window.scan_button.text(), label)
            self.assertEqual(state.load_settings()["language"], code)


class A10RightToLeft(Windowed):
    def test_hebrew_window(self):
        from PySide6.QtCore import Qt
        self.window.choose_language("he")
        window = self.open_window()
        self.assertEqual(window.layoutDirection(), Qt.LayoutDirection.RightToLeft)
        self.assertEqual(window.folder_edit.layoutDirection(), Qt.LayoutDirection.LeftToRight)
        self.scan(window)
        self.assertIn("Под вопросом", window.lost_video.text())
        self.assertIn("\u2068", i18n.tr("Копирую: {name}", name="a.mp4"))
        self.assertIn("\u2068", window.summary.toPlainText())


class A11Translations(unittest.TestCase):
    def test_no_russian_left_in_the_english_texts(self):
        allowed = ("Под вопросом", "Книги для сортировки")  # real folder names, the same in every language
        for russian, (english, hebrew) in i18n.TABLE.items():
            for text in (english, hebrew):
                for name in allowed:
                    text = text.replace(name, "")
                self.assertIsNone(re.search("[а-яА-ЯёЁ]", text), russian)


class A12BadData(Windowed):
    def test_empty_folder(self):
        empty = self.root / "empty"
        empty.mkdir()
        self.window.folder_edit.setText(str(empty))
        self.scan()
        self.assertEqual(self.window.rename_table.rowCount(), 0)
        self.assertTrue(self.window.rename_table.empty)
        self.window.grab()  # draws the "nothing to rename" text

    def test_broken_files_and_hebrew_names(self):
        (self.downloads / "сломанный.pdf").write_bytes(b"not a pdf")
        (self.downloads / "סרטון שבור.mp4").write_bytes(b"not a video")
        (self.downloads / "пустой.mp4").write_bytes(b"")
        self.scan()
        self.assertIn("Проверьте" if i18n.language() == "ru" else "Check", self.window.status.text())

    def test_error_in_background_work_is_shown(self):
        self.window._start(lambda progress: 1 / 0, lambda result: None)
        self.wait()
        self.assertIn("ZeroDivisionError", self.window.status.text())
        self.assertTrue(self.window.scan_button.isEnabled())

    def test_damaged_settings_are_kept_and_reported(self):
        settings = self.root / "data" / "settings.json"
        settings.parent.mkdir(exist_ok=True)
        settings.write_text('{"exclusions": ["важное"', encoding="utf-8")
        window = self.open_window()
        self.assertTrue(window.warning.isVisibleTo(window))
        self.assertTrue(settings.with_name("settings.json.bad").is_file())

    def test_busy_settings_file_is_not_overwritten(self):
        settings = self.root / "data" / "settings.json"
        settings.parent.mkdir(exist_ok=True)
        text = json.dumps({"exclusions": ["важное"]}, ensure_ascii=False)
        settings.write_text(text, encoding="utf-8")
        with mock.patch.object(Path, "read_text", side_effect=PermissionError(13, "busy")):
            window = self.open_window()
            self.scan(window)
        self.assertEqual(window.rename_table.rowCount(), 0)
        self.assertTrue(window.locked)
        self.assertEqual(settings.read_text(encoding="utf-8"), text)
        self.scan(window)  # free again
        self.assertEqual(window.settings["exclusions"], ["важное"])
        self.assertFalse(window.warning.isVisibleTo(window))

    def test_setup_window_leaves_a_damaged_file_for_the_program(self):
        settings = self.root / "data" / "settings.json"
        settings.parent.mkdir(exist_ok=True)
        settings.write_text("{", encoding="utf-8")
        state.save_settings(state.load_settings(keep=True))
        self.assertEqual(settings.read_text(encoding="utf-8"), "{")
        self.assertTrue(self.open_window().warning.text())

    def test_damaged_file_that_cannot_be_set_aside(self):
        settings = self.root / "data" / "settings.json"
        settings.parent.mkdir(exist_ok=True)
        settings.write_text("{", encoding="utf-8")
        with mock.patch("os.replace", side_effect=PermissionError(13, "read only")):
            state.load_settings()
        state.save_settings(dict(state.DEFAULTS))
        self.assertEqual(settings.read_text(encoding="utf-8"), "{")

    def test_settings_saved_by_notepad(self):
        settings = self.root / "data" / "settings.json"
        settings.parent.mkdir(exist_ok=True)
        settings.write_text(json.dumps({"exclusions": ["важное"]}, ensure_ascii=False), encoding="utf-8-sig")
        self.assertEqual(state.load_settings()["exclusions"], ["важное"])

    def test_log_that_cannot_be_written(self):
        journal = Journal()
        with mock.patch("builtins.open", side_effect=OSError("full disk")):
            journal.write("копирование", "a", "b")
        self.assertEqual((len(journal.results), bool(journal.error)), (1, True))

    def test_reserved_windows_names(self):
        self.assertEqual(names.sanitize("CON .x"), "_CON .x")
        self.assertEqual(names.sanitize("a\u202eb"), "ab")


class A13NothingPersonalInTheRepository(unittest.TestCase):
    """Only general patterns: the test must not contain anything private itself."""
    PATTERNS = {
        "an e-mail address": r"[\w.+-]+@(?!users\.noreply\.github\.com|anthropic\.com)[\w-]+\.[a-z]{2,}",
        "a Windows user folder": r"(?i)[a-z]:\\+Users\\+(?!Public\b|<)[\w .-]+\\",
        "a secret key": r"ghp_[A-Za-z0-9]{30}|github_pat_\w{30}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY",
    }

    def files(self):
        try:
            listed = subprocess.run(["git", "ls-files", "-z"], cwd=REPOSITORY, capture_output=True, check=True)
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("not a git copy")
        return [REPOSITORY / name for name in listed.stdout.decode("utf-8").split("\0") if name]

    def test_tracked_files(self):
        found = []
        for path in self.files():
            if path.suffix.lower() in (".ico", ".png") or not path.is_file() or path.parent.name == "licenses":
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            found += [f"{path.relative_to(REPOSITORY)}: {what}" for what, pattern in self.PATTERNS.items()
                      if re.search(pattern, text)]
        self.assertEqual(found, [])

    def test_personal_files_are_not_tracked(self):
        names_found = {p.name.lower() for p in self.files()}
        self.assertFalse(names_found & {"settings.json", "state.json", "log.txt", ".env", "claude.md"})


if __name__ == "__main__":
    unittest.main()
