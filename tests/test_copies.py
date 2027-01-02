"""Two copies of a recording: compared from start to end before either is offered for the Recycle Bin.
All recordings here are made by the tests themselves."""
import time
import unittest
from fractions import Fraction
from unittest import mock

from tests.base import Temporary, Windowed  # noqa: F401 - base sets up Qt

from core import cancel, clips, compare, dupes, i18n, meta, samples, scan

RATE = 8000


def speech(seconds, voice):
    """Made-up "speech": bursts with pauses; every voice number is another talk."""
    import numpy
    random, at = numpy.random.default_rng(voice), 0
    sound = numpy.zeros(int(seconds * RATE), dtype="float32")
    while at < len(sound):
        length = int(random.uniform(0.1, 0.5) * RATE)
        part = sound[at:at + length]
        part[:] = random.normal(0, random.uniform(0.05, 0.3), len(part))
        at += length + int(random.uniform(0.05, 0.4) * RATE)
    return sound


def lecture(path, pieces=((1, 0, 120),), width=160, height=120, silent_part=None):
    """A video made of pieces (voice, from, to) of talks that last ten minutes each. Voice 0 is a pause.
    The picture goes with the talk, so a piece that moves takes its pictures along."""
    import av
    import numpy
    talks, sound, shades = {}, [], []
    for voice, start, end in pieces:
        talk = talks.setdefault(voice, speech(600, voice) if voice else numpy.zeros(600 * RATE, "float32"))
        sound.append(talk[int(start * RATE):int(end * RATE)])
        shades += [(voice * 37 + int(start * 10 + number) // 50 * 11) % 200 + 20
                   for number in range(round((end - start) * 10))]
    sound = numpy.concatenate(sound)
    with av.open(str(path), "w") as container:
        picture = container.add_stream("mpeg4", rate=10)
        context = picture.codec_context
        context.width, context.height, context.pix_fmt = width, height, "yuv420p"
        audio = container.add_stream("aac", rate=RATE, layout="mono")
        for number, shade in enumerate(shades):
            frame = av.VideoFrame(width, height, "yuv420p")
            for index, plane in enumerate(frame.planes):
                plane.update(bytes([shade if index == 0 else 128]) * plane.buffer_size)
            container.mux(picture.encode(frame))
        container.mux(picture.encode())
        for position in range(0, len(sound), 1024):
            chunk = av.AudioFrame(format="fltp", layout="mono", samples=1024)
            data = sound[position:position + 1024].tobytes()
            chunk.planes[0].update(data.ljust(chunk.planes[0].buffer_size, b"\0")[:chunk.planes[0].buffer_size])
            chunk.sample_rate, chunk.pts, chunk.time_base = RATE, position, Fraction(1, RATE)
            container.mux(audio.encode(chunk))
        container.mux(audio.encode())
    return path


def item(path, below=""):
    stat = path.stat()
    result = scan.Item(path, stat.st_size, stat.st_mtime, stat.st_ctime, "video", below=below)
    result.cache["video"] = meta.video_info(path)
    return result


class WholeRecording(Temporary):
    def setUp(self):
        super().setUp()
        self.full = item(lecture(self.root / "full.mp4", width=320, height=240))

    def compare(self, name, pieces, **kwargs):
        return compare.compare(item(lecture(self.root / name, pieces, **kwargs)), self.full)

    def test_the_same_talk_in_a_smaller_picture(self):
        result = self.compare("small.mp4", ((1, 0, 120),))
        self.assertEqual((result.status, result.places), ("same", []))

    def test_a_stretch_that_differs_is_named_by_its_time(self):
        result = self.compare("other_end.mp4", ((1, 0, 50), (2, 50, 80), (1, 80, 120)))
        self.assertEqual(result.status, "differs")
        sound = [(low, high) for what, low, high, _ in result.places if what == "sound"]
        self.assertEqual(sound, [(50.0, 80.0)])

    def test_a_part_that_moved_because_of_a_pause_is_still_there(self):
        result = self.compare("pause.mp4", ((1, 0, 63), (0, 0, 2.5), (1, 63, 120)))
        self.full, longer = item(self.root / "pause.mp4"), self.full
        self.assertEqual([p for p in compare.compare(longer, self.full).places if p[0] == "sound"], [])
        self.assertIn(result.status, ("differs", "same"))  # the other way round the pause is extra

    def test_a_few_seconds_left_out_are_found(self):
        result = compare.compare(self.full, item(lecture(self.root / "less.mp4", ((1, 0, 63), (1, 66, 120)))))
        self.assertEqual([(low, high) for what, low, high, _ in result.places if what == "sound"], [(60.0, 70.0)])

    def test_another_talk_of_the_same_length(self):
        self.assertEqual(self.compare("another.mp4", ((3, 0, 120),)).status, "other")

    def test_a_silent_file_proves_nothing(self):
        self.assertEqual(self.compare("silent.mp4", ((0, 0, 120),)).status, "unsure")

    def test_other_pictures_under_the_same_sound_are_reported(self):
        self.full = item(samples_video(self.root / "light.mp4", shade=40))
        result = compare.compare(item(samples_video(self.root / "dark.mp4", shade=140)), self.full)
        self.assertEqual({p[0] for p in result.places}, {"picture"} if result.places else set())
        self.assertNotEqual(result.status, "same")


def samples_video(path, shade):
    samples.video(path, seconds=30, shade=shade, voice=1)
    return path


class Copies(Temporary):
    def find(self):
        return dupes.find(scan.scan(self.root, [], {})[0])

    def pairs(self, removals):
        return [(r.remove.name, r.keep.name) for r in removals]

    def test_a_copy_that_was_cut_off_goes_and_the_full_one_stays(self):
        lecture(self.root / "Урок про спину целиком.mp4", ((1, 0, 120),))
        lecture(self.root / "Запись с вебинара.mp4", ((1, 0, 70),))
        with mock.patch.object(compare, "HEAD_AT", 30):  # half a minute of sound at 0:30 finds the pair
            removals, unclear = self.find()
        self.assertEqual(self.pairs(removals), [("Запись с вебинара.mp4", "Урок про спину целиком.mp4")])
        self.assertIn(i18n.tr("обрезанная копия: оставляемый файл длиннее на {extra}", extra="0:50"),
                      removals[0].reason)
        self.assertEqual(removals[0].places, ())

    def test_a_smaller_file_with_a_hole_does_not_stay(self):
        lecture(self.root / "Плечи полная.mp4", width=320, height=240)
        small = lecture(self.root / "Плечи маленькая.mp4")
        data = bytearray(small.read_bytes())
        middle = len(data) // 2
        data[middle:middle + 80_000] = bytes(80_000)
        small.write_bytes(bytes(data))
        removals, unclear = self.find()
        self.assertEqual([r.keep.name for r in removals if r.keep.name == "Плечи маленькая.mp4"], [])

    def test_copies_in_folders_are_listed_and_the_smaller_one_takes_the_better_name(self):
        (self.root / "Крылова. Суставы").mkdir()
        lecture(self.root / "Крылова. Суставы" / "Крылова. Суставы. День 2.mp4", width=320, height=240)
        lecture(self.root / "videoplayback (3).mp4")
        items = scan.scan(self.root, [], {})[0]
        inner, others, _ = scan.below(self.root, [], {}, {})
        removals, _ = dupes.find(items, filed=inner + others)
        self.assertEqual(self.pairs(removals), [("Крылова. Суставы. День 2.mp4", "videoplayback (3).mp4")])
        self.assertEqual(removals[0].takes, self.root / "Крылова. Суставы" / "Крылова. Суставы. День 2.mp4")

    def test_stopped_halfway_the_rest_waits_for_the_next_run(self):
        lecture(self.root / "Шея.mp4", width=320, height=240)
        lecture(self.root / "Шея запись.mp4")
        later = []
        dupes.find(scan.scan(self.root, [], {})[0], later=later)
        self.assertEqual(len(later), 1)
        removals, unclear = [], []
        cancel.request()
        try:
            with self.assertRaises(cancel.Cancelled):
                dupes.verify(later, removals, unclear)
        finally:
            cancel.clear()
        self.assertEqual((removals, len(later)), ([], 1))
        dupes.verify(later, removals, unclear)
        self.assertEqual((len(removals), later), (1, []))
        with mock.patch("core.compare.compare", side_effect=AssertionError("compared again")):
            self.assertEqual(len(self.find()[0]), 1)  # remembered

    def test_a_piece_is_cut_out_where_two_copies_differ(self):
        path = lecture(self.root / "Шея.mp4")
        before = path.read_bytes()
        piece = clips.cut(path, 60, 70, "goes")
        self.assertEqual(path.read_bytes(), before)
        info = meta.video_info(piece)
        self.assertTrue(20 <= info["duration"] <= 45, info)
        self.assertEqual((info["width"], info["audio"]), (160, 1))


class TheList(Windowed):
    """The window: names first, the whole comparison after them, a list before the Recycle Bin."""

    def setUp(self):
        super().setUp()
        for path in self.downloads.iterdir():
            if path.is_dir():
                for inner in path.iterdir():
                    inner.unlink()
                path.rmdir()
            else:
                path.unlink()
        (self.downloads / "Курс шеи").mkdir()
        lecture(self.downloads / "Курс шеи" / "Занятие для шеи.mp4", width=320, height=240)
        lecture(self.downloads / "videoplayback (1).mp4")
        lecture(self.downloads / "Спина утро.mp4", ((4, 0, 120),), width=320, height=240)
        lecture(self.downloads / "Спина вечер.mp4", ((4, 0, 50), (5, 50, 70), (4, 70, 120)))
        (self.downloads / "пустой.mp4").write_bytes(b"")
        (self.downloads / "обрывок.pdf").write_bytes(b"not a pdf at all")

    def row(self, table, start):
        return next(n for n, cells in enumerate(self.rows(table)) if cells[0].startswith(start))

    def test_everything_through_the_window(self):
        from PySide6.QtCore import Qt
        self.scan(ticks=False)
        window, table = self.window, self.window.copy_table
        self.assertEqual(table.checked(), [])
        goes = sorted(cells[0].split("  (")[0] for cells in self.rows(table))
        self.assertEqual(goes, ["Курс шеи/Занятие для шеи.mp4".replace("/", __import__("os").sep), "Спина утро.mp4"])
        differing = self.row(table, "Спина утро")
        self.assertIn("0:50–1:10", self.rows(table)[differing][3])
        self.assertIn(i18n.tr("→ получит имя и место: {path}", path="Курс шеи"), self.rows(table)[self.row(table, "Курс шеи")][1])
        self.assertEqual([cells[0] for cells in self.rows(window.rename_table)[:2]], ["обрывок.pdf", "пустой.mp4"])

        table.select_all.click()  # "select all" leaves the pair that differs to a look
        self.assertEqual([r.remove.name for r in table.checked()], ["Занятие для шеи.mp4"])
        table.item(differing, 0).setCheckState(Qt.CheckState.Checked)

        before = self.files()
        window.review = lambda removals: []  # the person looks at the list and cancels
        self.delete()
        self.assertEqual((self.deleted, self.files()), ([], before))

        seen = []
        window.review = lambda removals: seen.extend(removals) or [r for r in removals if not r.places]
        self.delete()
        self.assertEqual(len(seen), 2)
        self.assertEqual(self.deleted, ["Занятие для шеи.mp4"])
        self.assertIn("Курс шеи/Занятие для шеи.mp4", self.files())  # the smaller one took its name and place
        self.assertNotIn("videoplayback (1).mp4", self.files())
        self.assertTrue((self.downloads / "Спина утро.mp4").exists())

    def test_the_list_and_the_differences(self):
        from ui.review import DifferDialog, ReviewDialog
        self.scan(ticks=False)
        removals = [r for r in self.window.removals]
        rows = [(r, self.window._copy_cells(r, r.how), "") for r in removals]
        dialog = ReviewDialog(rows, lambda *a: None, self.window)
        self.addCleanup(dialog.deleteLater)
        self.assertEqual(len(dialog.chosen()), 2)
        dialog.table.item(0, 0).setCheckState(__import__("PySide6.QtCore").QtCore.Qt.CheckState.Unchecked)
        self.assertEqual(len(dialog.chosen()), 1)
        opened = []
        self.window.opener = opened.append
        differing = next(r for r in removals if r.places)
        places = DifferDialog(differing, self.window.open_at, self.window)
        self.addCleanup(places.deleteLater)
        places.open("goes")
        places.open("stays")
        self.assertEqual(len(opened), 2)
        self.assertTrue(all(meta.video_info(p)["duration"] > 20 for p in opened))

    def test_stop_keeps_what_was_compared(self):
        real = compare.compare

        def stop_after_first(*args):
            result = real(*args)
            self.window.stop()
            return result

        with mock.patch("core.compare.compare", side_effect=stop_after_first):
            self.window.start_scan()
            self.wait()
        self.assertEqual(len(self.window.removals), 1)
        self.assertEqual(self.window.status.text(),
                         i18n.tr("Сверка остановлена, осталось пар: {count}. Они сверятся при следующем "
                                 "сканировании. Ничего не изменено.", count=1))
        self.assertIn(i18n.tr("ещё не сверены целиком"), [why for _, _, why in self.window.unclear])


if __name__ == "__main__":
    unittest.main()
