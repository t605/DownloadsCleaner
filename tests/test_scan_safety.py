"""One bad file never stops the scan, the log says everything, and real-world shaped names come out right."""
import os
import unicodedata
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tests.base import Temporary, Windowed

from core import compare, content, dupes, expand, folders, i18n, log, names, samples, scan, typos  # noqa: E402
from tests.test_read import lines  # noqa: E402


def named(root: Path, *relative, known=None):
    """The names the program offers for these (made-up) files, as the window works them out."""
    for number, name in enumerate(relative):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(name.encode() * (number + 1))
    items, _, found = scan.scan(root, [], {})
    inner, others, _ = scan.below(root, [], found, {})
    removals, _ = dupes.find(items, lambda *a: None, inner + others)
    items += inner
    typos.fix(items)
    expand.fix(items)
    folders.unify(root, items)
    scan.name_copies(removals, items)
    return {i.shown.replace(os.sep, "/"): i for i in items}


class OneBadFile(Temporary):
    def test_videos_of_one_length_and_different_sizes(self):
        samples.video(self.root / "Первый урок.mp4", seconds=2, voice=1)
        samples.video(self.root / "Второй урок.mp4", seconds=2, voice=2)
        with open(self.root / "Второй урок.mp4", "ab") as stream:
            stream.write(b"x" * 3_000_000)  # same length and picture, far apart in size
        items = scan.scan(self.root, [], {})[0]
        self.assertEqual(dupes.find(items, lambda *a: None)[0], [])

    def test_a_video_the_library_cannot_read_is_not_compared_and_not_remembered(self):
        for name, shade in (("Осанка запись.mp4", 60), ("Осанка д.2.mp4", 130)):
            samples.video(self.root / name, seconds=20, shade=shade, voice=1)
        with open(self.root / "Осанка д.2.mp4", "ab") as stream:
            stream.write(b"x")
        items = scan.scan(self.root, [], {})[0]
        with mock.patch("core.compare.compare", side_effect=IndexError("list index out of range")):
            self.assertEqual(dupes.find(items, lambda *a: None)[0], [])
        text = log.path().read_text(encoding="utf-8-sig")
        self.assertIn("IndexError: list index out of range", text)
        self.assertIn("Осанка", text)
        with mock.patch("core.compare.compare", return_value=compare.Result("other")) as again:
            dupes.find(items, lambda *a: None)
        again.assert_called()

    def test_a_name_that_cannot_be_worked_out_stays_and_the_others_get_theirs(self):
        real = scan._propose

        def broken(item, known):
            if "Сломанный" in item.name:
                raise IndexError("list index out of range")
            real(item, known)

        with mock.patch("core.scan._propose", broken):
            found = named(self.root, "Сломанный файл..mp4", "Крепкий сон..mp4")
        self.assertEqual(found["Сломанный файл..mp4"].proposed, "Сломанный файл.mp4")  # only the extra dot goes
        self.assertEqual(found["Крепкий сон..mp4"].proposed, "Крепкий сон.mp4")
        self.assertIn("Сломанный файл", log.path().read_text(encoding="utf-8-sig"))


class EverythingIsLogged(Windowed):
    def text(self):
        return log.path().read_text(encoding="utf-8-sig")

    def test_scan_names_and_actions_are_written_down(self):
        self.scan()
        self.window.do_rename()
        written = self.text()
        for wanted in ("Downloads Cleaner", "scan started", "scan result", "file: ", "action: ", "status: "):
            self.assertIn(wanted, written)
        self.assertTrue(self.window.journal_button.isEnabled())

    def test_one_failed_check_keeps_the_rest_of_the_scan(self):
        with mock.patch("core.folders.unify", side_effect=IndexError("list index out of range")):
            self.scan(ticks=False)
        self.assertTrue(self.window.rename_table.rowCount())
        self.assertIn(i18n.tr("серии"), self.window.status.text())
        self.assertIn("Traceback", self.text())

    def test_a_scan_that_fails_says_where_the_log_is(self):
        with mock.patch("core.scan.scan", side_effect=IndexError("list index out of range")):
            self.scan(ticks=False)
        self.assertIn(i18n.tr("Ошибка: {text}. Подробности в журнале: кнопка «Журнал».",
                              text="IndexError: list index out of range"), self.window.status.text())
        self.assertIn("Traceback", self.text())


class NamesAsPeopleWriteThem(Temporary):
    def proposed(self, *relative):
        return {name: item.proposed for name, item in named(self.root, *relative).items()}

    def test_one_dot_before_the_extension(self):
        written = ("Крепкий сон..mp4", "Ровная спина...mp4", "Лёгкие ноги . .mp4", "Тихий вечер .mp4",
                   "Мягкая растяжка д.2..mp4", "Гимнастика для глаз….mp4", "Утренняя зарядка..pdf")
        for before, after in self.proposed(*written).items():
            self.assertNotRegex(after, r"\.\.|…|[\s.]\.(mp4|pdf)$", before)

    def test_the_day_follows_the_title_and_the_web_page_leftovers_go(self):
        found = self.proposed(
            "[04 мая в 15_00] 2ой день онлайн-курса &quot;ТИХИЙ САД&quot;.mp4",
            "3-й день _Крепкий сон без лекарств_.mp4",
            "Ровная спина_ простые упражнения.mp4",
            "Чудесная растяжка 1 день.mp4",
            "Лёгкое дыхание #здоровье #сон.mp4")
        self.assertEqual(sorted(found.values()), sorted([
            "ТИХИЙ САД. День 2.mp4", "Крепкий сон без лекарств. День 3.mp4",
            "Ровная спина - простые упражнения.mp4", "Чудесная растяжка. День 1.mp4", "Лёгкое дыхание.mp4"]))

    def test_shortenings_are_written_out_in_the_form_the_sentence_asks_for(self):
        pairs = {
            "Формула здор. суст. и позвон. д.1.mp4": "Формула здоровых суставов и позвоночника. День 1.mp4",
            "Формула здор. нервн. сист. и мозга.mp4": "Формула здоровой нервной системы и мозга.mp4",
            "Лучшие методы оздор. для своих.mp4": "Лучшие методы оздоровления для своих.mp4",
            "Нов. секр. крепкого сна.mp4": "Новые секреты крепкого сна.mp4",
            "Привычка, кот. мешает спать.mp4": "Привычка, которая мешает спать.mp4",
            "10 движений кот. разрушают позв..mp4": "10 движений, которые разрушают позвоночник.mp4",
            "Убийцы вен и сос. д.1.mp4": "Убийцы вен и сосудов. День 1.mp4",
            "Экспресс-диагн. по языку.mp4": "Экспресс-диагностика по языку.mp4",
            "Пошаг. план избавл от болей.mp4": "Пошаговый план избавления от болей.mp4",
        }
        found = self.proposed(*pairs)
        for before, after in pairs.items():
            self.assertEqual(found[before], after)

    def test_first_letter_numbers_commas_and_a_date_written_in_two_halves(self):
        pairs = {
            "тихий вечер для спины.mp4": "Тихий вечер для спины.mp4",
            "спокойное утро1.mp4": "Спокойное утро 1.mp4",
            "Занятие (только для своих)от 12.08.mp4": "Занятие (только для своих) от 12.08.mp4",
            "Крепкое сердце 12. 03 .д.1..mp4": "Крепкое сердце 12.03. День 1.mp4",
        }
        found = self.proposed(*pairs)
        for before, after in pairs.items():
            self.assertEqual(found[before], after)

    def test_initials_of_a_series_and_a_code_no_name_spells_out(self):
        found = named(self.root, "Тихая Гавань - сон без лекарств.mp4", "тихая гавань1.mp4",
                      "ТГ точки покоя.mp4", "ПЗ Пре 1.mp4")
        self.assertEqual(found["ТГ точки покоя.mp4"].proposed, "Тихая Гавань. Точки покоя.mp4")
        self.assertIn("ПЗ", found["ПЗ Пре 1.mp4"].note)
        self.assertEqual(found["ПЗ Пре 1.mp4"].proposed, "ПЗ Пре 1.mp4")

    def test_a_letter_kept_as_two_signs_is_not_a_typo(self):
        name = unicodedata.normalize("NFD", "Крепкий сон от ста болезней.mp4")
        after = self.proposed(name)[name]
        self.assertEqual(after, "Крепкий сон от ста болезней.mp4")

    def test_one_course_of_the_folders_own_author(self):
        root = self.root / "вербак"
        root.mkdir()
        found = named(root, "Вербак 5 секрет . терпения и долголет. д.4..mp4",
                      "Вербак 5 секрет. терпения и долголет. д.1..mp4",
                      "Вербак 5 секретов терпения и активн. долголет. д.5..mp4",
                      "Вербак 5секрет. терпения и долголет. д.2..mp4")
        self.assertEqual(sorted(i.proposed for i in found.values()),
                         [f"Вербак. 5 секретов терпения и долголетия. День {n}.mp4" for n in (1, 2, 4, 5)])

    def test_an_initial_and_a_mention_of_the_author(self):
        root = self.root / "вербак"
        root.mkdir()
        found = named(root, "Д. Вербак Лёгкие ноги.mp4", "Урок садоводства от Данилы Вербак.mp4",
                      "Вербак 1).mp4")
        self.assertEqual(found["Д. Вербак Лёгкие ноги.mp4"].proposed, "Вербак. Лёгкие ноги.mp4")
        for name in ("Урок садоводства от Данилы Вербак.mp4", "Вербак 1).mp4"):
            self.assertEqual(found[name].proposed, name)

    def test_the_folder_of_the_course_spells_the_short_names(self):
        found = self.proposed("Кулинарные секреты/Кулин. секр. д.3..mp4",
                              "отложенное/Кулинар. секр. д.2.mp4")
        self.assertEqual(found["Кулинарные секреты/Кулин. секр. д.3..mp4"], "Кулинарные секреты. День 3.mp4")
        self.assertEqual(found["отложенное/Кулинар. секр. д.2.mp4"], "Кулинарные секреты. День 2.mp4")

    def test_a_rare_whole_word_is_not_taken_for_a_shortened_one(self):
        name = "Чеклист при проблемах с мочеиспусканием.mp4"
        item = named(self.root, name)[name]
        self.assertEqual((item.proposed, item.needs_reading), (name, False))

    def test_a_part_stays_a_part(self):
        found = self.proposed("Первые грядки на даче (Часть №1).mp4",
                              "Первые грядки на даче (Часть №2).mp4")
        self.assertEqual(sorted(found.values()), ["Первые грядки на даче. Часть 1.mp4",
                                                  "Первые грядки на даче. Часть 2.mp4"])

    def test_two_files_of_one_folder_never_get_one_name(self):
        found = self.proposed("Огород- весенняя посадка.mp4", "Огород_ весенняя посадка.mp4")
        self.assertEqual(len({after.lower() for after in found.values()}), 2)

    def test_a_saved_web_page_keeps_its_files(self):
        found = self.proposed("Статья_files/Старение_после_45..mp4", "Крепкий сон..mp4")
        self.assertEqual(list(found), ["Крепкий сон..mp4"])

    def test_no_second_folder_for_a_course_that_has_one(self):
        root = self.root / "курсы"
        root.mkdir()
        found = named(root, "Тихий сад и огород/записи/Тихий сад и огород. День 1.mp4",
                      "Тихий сад и огород/записи/Тихий сад и огород. День 2.mp4")
        self.assertEqual(folders.plan(root, list(found.values()), []), [])


class FromInsideTheFile(Temporary):
    def item(self, name):
        path = self.root / name
        path.write_bytes(b"x")
        item = scan.Item(path, 1, 0.0, 0.0, scan.kind_of(path))
        scan.propose(item, {})
        return item

    def test_a_name_that_says_what_it_is_is_not_replaced(self):
        item = self.item("Крепкий сон без лекарств.mp4")
        content.apply(item, content.Found("Осталось много времени до сна", "", "screen"), lambda name: False)
        self.assertEqual(item.proposed, "Крепкий сон без лекарств.mp4")

    def test_a_name_that_says_nothing_is(self):
        item = self.item("videoplayback.mp4")
        content.apply(item, content.Found("Крепкий сон без лекарств", "", "screen"), lambda name: False)
        self.assertEqual(item.proposed, "Крепкий сон без лекарств.mp4")

    def test_adverts_and_waiting_texts_are_no_titles(self):
        for text in ("Осталось 26 мест из 100", "Спешите записаться", "Субтитры сделал кто-то",
                     "Продолжение следует"):
            self.assertEqual(content.title_from(text), "", text)
        self.assertEqual(content.from_screen(lines(("Осталось 12 мест из 50", 0.1, 0.3)), {})[0], "")

    def test_music_heard_as_another_language_is_listened_to_as_russian(self):
        asked = []

        def segment(text, sure):
            return SimpleNamespace(text=text, avg_logprob=-0.2 if sure else -1.6, compression_ratio=1.5,
                                   no_speech_prob=0.1)

        class Whisper:
            def transcribe(self, sound, language=None, **options):
                asked.append(language)
                if language is None:
                    return iter([segment("Mae'n cael", True)]), SimpleNamespace(language="cy")
                return iter([segment("la la la", False), segment("Крепкий сон", True)]), \
                    SimpleNamespace(language=language)

        reader = content.Reader()
        reader.whisper = Whisper()
        with mock.patch("core.content.audio", return_value=[0.0]):
            self.assertEqual(reader.speech(self.root / "a.mp4", 0, 60), "Крепкий сон")
        self.assertEqual(asked, [None, "ru"])


if __name__ == "__main__":
    unittest.main()
