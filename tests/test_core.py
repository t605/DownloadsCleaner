import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from core import actions, dupes, folders, install, names, onkey, samples, scan, state
from core.journal import Journal
from tools.make_test_folder import make


class Names(unittest.TestCase):
    def test_sanitize(self):
        self.assertEqual(names.sanitize("«Сон»: утро — вечер?"), "Сон - утро - вечер")
        self.assertEqual(names.sanitize('a\\b/c*d?"e<f>g|h'), "a b c d e f g h")
        self.assertEqual(names.sanitize("CON"), "_CON")
        self.assertEqual(names.sanitize("Название. "), "Название")

    def test_author_from_name(self):
        split = names.split_author_title
        self.assertEqual(split("Луганский. Здоровая спина", "video", {}), ("Луганский", "Здоровая спина"))
        self.assertEqual(split("Сергей Ли - Дыхание", "video", {}), ("Сергей Ли", "Дыхание"))
        self.assertEqual(split("Анатомия - Иван Петров", "pdf", {}), ("Иван Петров", "Анатомия"))
        self.assertEqual(split("Книга (Анна Бонина)", "pdf", {}), ("Анна Бонина", "Книга"))
        self.assertEqual(split("И. И. Петров. Позвоночник", "video", {}), ("И. И. Петров", "Позвоночник"))
        self.assertEqual(split("Вейд_Растяжка_720p", "video", {"вейд": "Вейд"}), ("Вейд", "Растяжка"))

    def test_no_false_authors(self):
        for stem in ("Медитация. Утро", "Урок 3. Шея", "Йога - Нидра", "a81f3c9e0b7d4456", "VID_20261224_101500"):
            self.assertEqual(names.split_author_title(stem, "video", {})[0], "", stem)

    def test_formats(self):
        self.assertEqual(names.build_name("video", "Вейд", "Урок: 1", ".MP4"), "Вейд. Урок - 1.mp4")
        self.assertEqual(names.build_name("pdf", "Иван Петров", "Атлас", ".pdf"), "Иван Петров - Атлас.pdf")
        self.assertEqual(names.surname_of("Сергей Ли"), "Ли")
        self.assertEqual(names.surname_of("Бонина Анна"), "Бонина")


class Folder(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        os.environ["DOWNLOADS_CLEANER_DATA"] = str(self.root / "data")
        make(self.root)
        self.downloads = self.root / "Downloads"
        self.items, self.skipped, self.known = scan.scan(self.downloads, [], {})
        self.journal = Journal()

    def tearDown(self):
        os.environ.pop("DOWNLOADS_CLEANER_DATA")
        self.temp.cleanup()

    def item(self, name):
        return next(i for i in self.items if i.name == name)

    def test_left_alone(self):
        for name in ("setup.exe", "desktop.ini", "movie.mp4.crdownload",
                     "_0123456789abcdef0123456789abcdef_Intro_MP4_1080.mp4"):
            self.assertIn(name, self.skipped)

    def test_proposals(self):
        self.assertEqual(self.item("download (3).pdf").proposed, "Иван Петров - Анатомия движения.pdf")
        self.assertEqual(self.item("Здоровая спина - Сергей Ли.pdf").proposed, "Сергей Ли - Здоровая спина.pdf")
        self.assertEqual(self.item("Луганский. Спина 360p.mp4").proposed, "Луганский. Спина.mp4")
        hashed = self.item("a81f3c9e0b7d4456.mp4")
        self.assertEqual((hashed.proposed, hashed.note), (hashed.name, "имя непонятное, впишите сами"))

    def test_copies(self):
        removals, unclear = dupes.find(self.items)
        found = {r.remove.name: r.keep.name for r in removals}
        self.assertEqual(found["Картавенко. Плечи (1).mp4"], "Картавенко. Плечи.mp4")
        self.assertEqual(found["Луганский. Спина 720p.mp4"], "Луганский. Спина 360p.mp4")
        self.assertIn("Арсенян колено запись.mp4", found)
        self.assertEqual(len(found), 3, found)
        self.assertIn("у меньшего файла нет звука", [why for _, _, why in unclear])

    def test_changed_file_is_not_deleted(self):
        removals, _ = dupes.find(self.items)
        with open(removals[0].keep.path, "ab") as stream:
            stream.write(b"x")
        deleted = []
        self.assertFalse(actions.remove(removals[0], self.journal, deleted.append))
        self.assertEqual(deleted, [])

    def test_never_overwrites(self):
        item = self.item("a81f3c9e0b7d4456.mp4")
        before = (self.downloads / "Чек-лист утро.pdf").read_bytes()
        self.assertFalse(actions.rename(item, "Чек-лист утро.pdf", self.journal))
        self.assertTrue(item.path.exists())
        self.assertEqual((self.downloads / "Чек-лист утро.pdf").read_bytes(), before)
        (self.downloads / "Под вопросом").mkdir()
        (self.downloads / "Под вопросом" / item.name).write_bytes(b"old")
        move = folders.plan_no_author(self.downloads, [item], "video")[0]
        self.assertFalse(actions.move(move, self.downloads, self.journal))
        self.assertEqual((self.downloads / "Под вопросом" / item.name).read_bytes(), b"old")

    def test_folders(self):
        moves = folders.plan(self.downloads, self.items, [], ["Сусак"])
        targets = {m.source.name: m.folder for m in moves}
        self.assertEqual(targets["Маматов - Курс массажа"], "Маматов")
        self.assertEqual(targets["Маматов - Курс дыхания"], "Маматов")
        self.assertEqual(targets["Маматов. Стопы.mp4"], "Маматов")
        self.assertEqual(targets["Луганский. Спина 360p.mp4"], "Луганский")
        self.assertEqual(targets["Здоровая спина - Сергей Ли.pdf"], "Ли")
        self.assertNotIn("a81f3c9e0b7d4456.mp4", targets)
        for move in sorted(moves, key=lambda m: m.item is None):
            actions.move(move, self.downloads, self.journal)
        self.assertTrue((self.downloads / "Маматов" / "Маматов - Курс массажа" / "урок 1.mp4").exists())

    def test_new_since_last_run(self):
        for item in self.items:
            item.proposed = item.name  # nothing is waiting for a new name
        state.remember(self.downloads, self.items)
        samples.pdf(self.downloads / "Новая.pdf")
        last, processed = state.last_run(self.downloads)
        self.assertTrue(last)
        items, _, _ = scan.scan(self.downloads, [], processed)
        self.assertEqual([i.name for i in items if i.new], ["Новая.pdf"])

    def test_disk(self):
        disk = self.root / "OnKey"
        shutil.copy2(self.downloads / "Чек-лист утро.pdf", disk / "Чек-лист утро.pdf")
        shutil.copy2(self.downloads / "Маматов. Стопы.mp4", disk / "другое имя.mp4")
        (disk / "download (3).pdf").write_bytes(b"different")
        tasks, _ = onkey.compare(self.downloads, disk, [], fs="NTFS")
        status = {t.relative: t.status for t in tasks}
        self.assertEqual(status["Чек-лист утро.pdf"], "present")
        self.assertEqual(status["Маматов. Стопы.mp4"], "elsewhere")
        self.assertEqual(status["download (3).pdf"], "conflict")
        self.assertEqual(status["Маматов - Курс массажа/урок 1.mp4"], "copy")
        self.assertNotIn("setup.exe", status)
        before = sorted(p.relative_to(self.downloads) for p in self.downloads.rglob("*"))
        for task in tasks:
            if task.status == "copy":
                self.assertTrue(onkey.copy_one(self.downloads, disk, task, self.journal))
        self.assertEqual(before, sorted(p.relative_to(self.downloads) for p in self.downloads.rglob("*")))
        self.assertEqual((disk / "download (3).pdf").read_bytes(), b"different")
        self.assertFalse(list(disk.rglob("*.dcpart")))
        again, _ = onkey.compare(self.downloads, disk, [], fs="NTFS")
        self.assertFalse([t for t in again if t.status == "copy"])

    def test_fat32_limit(self):
        (self.downloads / "большой.mp4").write_bytes(b"x" * 1_000_000)
        with mock.patch.object(onkey, "FAT32_LIMIT", 999_999):  # no real 4 GB file needed
            tasks, _ = onkey.compare(self.downloads, self.root / "OnKey", [], fs="FAT32")
        self.assertEqual(next(t for t in tasks if t.relative == "большой.mp4").status, "too_big")

    def test_disk_inside_source_is_refused(self):
        self.assertTrue(onkey.check_folders(self.downloads, self.downloads / "Луганский"))
        self.assertFalse(onkey.check_folders(self.downloads, self.root / "OnKey"))



class Careful(unittest.TestCase):
    def test_ordinary_words_are_not_authors(self):
        for stem in ("Здоровая Спина. Утро", "Основа. Дыхание", "Праздник. Утро", "Утренняя Зарядка - Шея"):
            self.assertEqual(names.split_author_title(stem, "video", {})[0], "", stem)

    def test_part_numbers_stay(self):
        self.assertEqual(names.split_author_title("Луганский. Спина (2)", "video", {}), ("Луганский", "Спина (2)"))
        self.assertTrue(names.is_meaningless("download (3)"))

    def test_folder_of_a_word_is_not_an_author(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("Работа", "Вейд", "Анатомия - 1", "Анатомия - 2"):
                (root / name).mkdir()
            (root / "Вейд" / "Вейд. Урок.mp4").write_bytes(b"x")
            known = scan.author_folders(root, [])
            self.assertEqual(set(known), {"вейд"})
            self.assertEqual(folders.plan(root, [], [], (), known), [])



class Install(unittest.TestCase):
    def test_setup_name(self):
        self.assertTrue(install.is_setup("DownloadsCleaner-Setup.exe"))
        self.assertTrue(install.is_setup("DownloadsCleaner-Setup (1).exe"))
        self.assertFalse(install.is_setup("DownloadsCleaner.exe"))
        # as the build names them, with the version
        self.assertTrue(install.is_setup("DownloadsCleaner-1.4.2-Setup.exe"))
        self.assertTrue(install.is_setup("DownloadsCleaner-1.4.2-Setup (1).exe"))
        self.assertFalse(install.is_setup("DownloadsCleaner-1.4.2.exe"))

    def test_install_and_remove(self):
        with tempfile.TemporaryDirectory() as temp, mock.patch.dict(os.environ, {"LOCALAPPDATA": temp}):
            source = Path(temp) / "DownloadsCleaner-Setup.exe"
            source.write_bytes(b"MZ program")
            scripts, entries, deleted = [], [], []
            exe = install.install(source, run=lambda script, path: scripts.append(script), add_entry=entries.append)
            self.assertEqual(exe, Path(temp) / "Programs" / "DownloadsCleaner" / "DownloadsCleaner.exe")
            self.assertEqual(exe.read_bytes(), b"MZ program")
            self.assertEqual(entries, [exe])
            install.uninstall(run=lambda script, path: scripts.append(script),
                              remove_entry=lambda: entries.clear(), delete=deleted.append)
            self.assertEqual((entries, deleted), ([], [exe]))
            self.assertEqual(len(scripts), 2)


if __name__ == "__main__":
    unittest.main()
