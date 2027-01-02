"""The "Select all / Deselect all" box above every list with ticks."""
import unittest

from PySide6.QtCore import Qt

from tests.base import Windowed

CHECKED, HALF, NONE = Qt.CheckState.Checked, Qt.CheckState.PartiallyChecked, Qt.CheckState.Unchecked


class SelectAll(Windowed):
    def boxes(self, table):
        return [table.item(line, 0).checkState() == CHECKED for line in range(table.rowCount())]

    def clear_then_tick_one(self, table, button):
        """His case: everything off with the box, then one file."""
        box = table.select_all
        if box.checkState() != CHECKED:
            box.click()
        self.assertEqual(box.checkState(), CHECKED)
        box.click()
        self.assertEqual((box.checkState(), table.checked()), (NONE, []))
        self.assertFalse(button.isEnabled())
        line = table._selectable.index(True)
        table.item(line, 0).setCheckState(CHECKED)
        self.assertEqual(len(table.checked()), 1)
        self.assertTrue(button.isEnabled())
        self.assertIn("(1)", button.text())
        self.assertIn(box.checkState(), (HALF, CHECKED))

    def assert_nothing_ticked(self, window):
        tables = (window.rename_table, window.copy_table, window.move_table, window.lost_table, window.disk_table)
        for table in tables:
            self.assertEqual(table.checked(), [])
            self.assertFalse(any(self.boxes(table)))
            self.assertEqual(table.select_all.checkState(), NONE)
        for button in (window.rename_button, window.delete_button, window.move_button, window.lost_video,
                       window.lost_pdf, window.copy_button):
            self.assertFalse(button.isEnabled(), button.text())

    def test_nothing_is_ticked_by_the_program(self):
        self.scan(ticks=False)
        window = self.window
        self.assertTrue(window.rename_table.rowCount() and window.copy_table.rowCount()
                        and window.move_table.rowCount() and window.lost_table.rowCount())
        self.assert_nothing_ticked(window)
        self.assertFalse(window.only_new.isChecked())
        window._show_again()
        self.assert_nothing_ticked(window)
        window.choose_language("he")
        self.assert_nothing_ticked(window)
        self.tick_sure()
        self.scan(ticks=False)  # what was ticked before is not carried into a new scan
        self.assert_nothing_ticked(window)
        self.disk.mkdir(exist_ok=True)
        window.set_mode(1)
        window.disk_edit.setText(str(self.disk))
        self.scan(ticks=False)
        self.assertTrue(window.disk_table.rowCount())
        self.assert_nothing_ticked(window)

    def test_rename(self):
        self.scan()
        table = self.window.rename_table
        if table.select_all.checkState() != CHECKED:
            table.select_all.click()
        for key, ticked, may in zip(table._keys, self.boxes(table), table._selectable):
            self.assertEqual(ticked, may, key.name)
        copies = {r.remove.name for r in self.window.removals}
        named = {i.name: i.proposed for i in table.checked()}
        self.assertTrue(copies & set(named), "a copy is renamed like any other file")
        self.assertEqual(len({name.lower() for name in named.values()}), len(named), "and gets its own name")
        self.clear_then_tick_one(table, self.window.rename_button)
        self.window._show_again()  # the choice survives a redraw
        self.assertEqual(len(table.checked()), 1)

    def test_copies_never_include_the_kept_file(self):
        self.scan()
        table = self.window.copy_table
        self.clear_then_tick_one(table, self.window.delete_button)
        table.select_all.click()  # half -> all
        self.assertEqual(table.select_all.checkState(), CHECKED)
        removals = table.checked()
        kept = [r.keep for r in removals if r.keep not in [other.remove for other in removals]]
        self.assertTrue(kept)
        self.delete()
        self.assertTrue(all(item.path.exists() for item in kept))
        self.assertFalse({item.name for item in kept} & set(self.deleted))

    def test_folders_and_no_author(self):
        self.scan()
        self.clear_then_tick_one(self.window.move_table, self.window.move_button)
        table = self.window.lost_table
        table.select_all.click()
        table.select_all.click()
        if table.select_all.checkState() == CHECKED:
            table.select_all.click()
        self.assertEqual(table.checked(), [])
        self.assertFalse(self.window.lost_video.isEnabled() or self.window.lost_pdf.isEnabled())

    def test_disk_ticks_only_what_can_be_copied(self):
        self.disk.mkdir(exist_ok=True)
        (self.disk / "download (3).pdf").write_bytes(b"another file with the same name")
        self.window.set_mode(1)
        self.window.disk_edit.setText(str(self.disk))
        self.scan()
        table = self.window.disk_table
        self.assertEqual(table.select_all.checkState(), CHECKED)
        self.assertTrue(any(not may for may in table._selectable), "the sample disk has files that are skipped")
        self.clear_then_tick_one(table, self.window.copy_button)
        table.select_all.click()
        self.assertTrue(all(task.status == "copy" for task in table.checked()))
        self.assertEqual(len(table.checked()), sum(table._selectable))

    def test_empty_list_and_other_languages(self):
        self.assertFalse(self.window.rename_table.select_all.isEnabled())
        for code, text in (("ru", "Выбрать все / Снять все"), ("he", "בחירת הכול / ביטול הכול")):
            self.window.choose_language(code)
            window = self.open_window()
            self.assertEqual(window.disk_table.select_all.text(), text)
        self.assertIsNone(window.unclear_table.select_all)


if __name__ == "__main__":
    unittest.main()
