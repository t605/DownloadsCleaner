"""A table with a tick box in the first column, and a background worker."""
from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QAbstractItemView, QCheckBox, QHeaderView, QTableWidget, QTableWidgetItem

from core import cancel, log
from core.i18n import tr

from . import theme
from .language import shown


class SelectAll(QCheckBox):
    """Ticked: every row is ticked. Half: some are. A click ticks all, the next one clears all."""

    def nextCheckState(self):
        self.setCheckState(Qt.CheckState.Unchecked if self.checkState() == Qt.CheckState.Checked
                           else Qt.CheckState.Checked)


class CheckTable(QTableWidget):
    changed = Signal()
    edited = Signal(object, str)        # key of the row, new text

    def __init__(self, headers, stretch, editable=None, checkable=True):
        super().__init__(0, len(headers) + (1 if checkable else 0))
        self.checkable, self.editable = checkable, editable
        self.offset = 1 if checkable else 0
        self.setHorizontalHeaderLabels(([""] if checkable else []) + headers)
        self.verticalHeader().setVisible(False)
        self.setTabKeyNavigation(False)  # Tab leaves the table; arrows move inside it
        self.empty = ""                  # what to say when there is nothing to show
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        header = self.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        if checkable:
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
            self.setColumnWidth(0, 36)
        for index, share in enumerate(stretch):
            column = index + self.offset
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch if share
                                        else QHeaderView.ResizeMode.ResizeToContents)
        self._keys, self._defaults, self._filling = [], [], False
        self._selectable = []  # may "select all" tick this row?
        self.itemChanged.connect(self._item_changed)
        self.select_all = None
        if checkable:
            self.select_all = SelectAll(tr("Выбрать все / Снять все"))
            self.select_all.setTristate(True)
            self.select_all.setEnabled(False)
            self.select_all.clicked.connect(
                lambda _=False: self.set_all(self.select_all.checkState() == Qt.CheckState.Checked))
            self.changed.connect(self._show_all_state)

    def fill(self, rows, selectable=None):
        """rows: (key, [cell texts], checked, tone) where tone is '', 'warn' or 'good'.
        selectable(key): False for a row that "select all" must leave alone."""
        self._filling = True
        self._selectable = [selectable is None or bool(selectable(row[0])) for row in rows]
        self._keys = [row[0] for row in rows]
        self._defaults = [bool(row[2]) for row in rows]
        self.setRowCount(0)  # refilling rows in place gets very slow with many of them
        self.setRowCount(len(rows))
        for line, (_, cells, checked, tone) in enumerate(rows):
            if self.checkable:
                box = QTableWidgetItem()
                box.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
                box.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
                self.setItem(line, 0, box)
            for index, text in enumerate(cells):
                cell = QTableWidgetItem(shown(text))
                flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                if index == self.editable:
                    flags |= Qt.ItemFlag.ItemIsEditable
                cell.setFlags(flags)
                cell.setToolTip(text)
                if tone and index == len(cells) - 1:
                    cell.setForeground(QColor(theme.WARN if tone == "warn" else theme.GOOD))
                self.setItem(line, index + self.offset, cell)
        self._filling = False
        self.changed.emit()

    def hint(self, line, text):
        """A longer tooltip for a row. Setting it must not count as typing into the table."""
        self._filling = True
        for column in range(self.offset, self.columnCount()):
            self.item(line, column).setToolTip(text)
        self._filling = False

    def keyPressEvent(self, event):
        line = self.currentRow()
        if self.checkable and event.key() == Qt.Key.Key_Space and line >= 0:
            box = self.item(line, 0)
            box.setCheckState(Qt.CheckState.Unchecked if box.checkState() == Qt.CheckState.Checked
                              else Qt.CheckState.Checked)
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.empty and not self.rowCount():
            painter = QPainter(self.viewport())
            painter.setPen(QColor(theme.MUTED))
            painter.drawText(self.viewport().rect(), Qt.AlignmentFlag.AlignCenter, self.empty)

    def changes(self):
        """(key, ticked) for the rows the person set differently from how the program showed them."""
        ticked = {id(k) for k in self.checked()}
        return [(key, id(key) in ticked) for key, default in zip(self._keys, self._defaults)
                if (id(key) in ticked) != default]

    def checked(self):
        return [key for line, key in enumerate(self._keys)
                if self.checkable and self.item(line, 0).checkState() == Qt.CheckState.Checked]

    def set_all(self, state: bool):
        """Ticks every row that may be ticked, or clears every row."""
        self._filling = True  # one message at the end, not one per row
        for line in range(self.rowCount()):
            if not state:
                self.item(line, 0).setCheckState(Qt.CheckState.Unchecked)
            elif self._selectable[line]:
                self.item(line, 0).setCheckState(Qt.CheckState.Checked)
        self._filling = False
        self.changed.emit()

    def _show_all_state(self):
        ticked = [self.item(line, 0).checkState() == Qt.CheckState.Checked for line in range(self.rowCount())]
        mine = [tick for tick, may in zip(ticked, self._selectable) if may]
        if mine and all(mine):
            state = Qt.CheckState.Checked
        elif any(ticked):
            state = Qt.CheckState.PartiallyChecked
        else:
            state = Qt.CheckState.Unchecked
        self.select_all.setCheckState(state)
        self.select_all.setEnabled(bool(mine) or any(ticked))

    def _item_changed(self, cell):
        if self._filling:
            return
        if self.editable is not None and cell.column() == self.editable + self.offset:
            self.edited.emit(self._keys[cell.row()], cell.text())
        else:
            self.changed.emit()


class Worker(QThread):
    progress = Signal(str, int, int)
    done = Signal(object)
    failed = Signal(str)
    stopped = Signal()

    def __init__(self, job, parent=None):
        super().__init__(parent)
        self.job = job

    def run(self):
        try:
            self.done.emit(self.job(self.progress.emit))
            log.write("work finished")
        except cancel.Cancelled:
            log.write("work stopped by the person")
            self.stopped.emit()
        except Exception as error:  # shown to the person instead of a silent stop
            log.error("work failed")
            self.failed.emit(f"{type(error).__name__}: {error}")
