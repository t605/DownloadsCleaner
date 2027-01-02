"""Two windows for the copies: where two files differ, and the list of what is about to go to the
Recycle Bin."""
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from core import compare
from core.i18n import tr

from .theme import GlassDialog
from .widgets import CheckTable


def _button(text, slot, primary=False):
    result = QPushButton(text)
    if primary:
        result.setObjectName("primary")
    result.setAutoDefault(False)  # Enter must not press a button the person did not aim at
    result.clicked.connect(lambda _=False: slot())
    return result


class DifferDialog(GlassDialog):
    """The places where the file that goes is not found in the one that stays. open_at(removal, place, side)
    opens one of the two files there; side is "goes" or "stays"."""

    def __init__(self, removal, open_at, parent):
        super().__init__(parent)
        self.removal, self.open_at = removal, open_at
        self.setWindowTitle(tr("Что различается"))
        self.resize(760, 420)
        layout = QVBoxLayout(self)
        for text in (tr("Уйдёт в Корзину: {name}", name=removal.remove.shown),
                     tr("Останется: {name}", name=removal.keep.shown)):
            label = QLabel(text)
            label.setWordWrap(True)
            layout.addWidget(label)
        self.table = CheckTable([tr("Что"), tr("Где в уходящем файле"), tr("Где в остающемся")],
                                [True, False, False], checkable=False)
        words = {"sound": tr("звук другой или его нет"), "picture": tr("кадры другие")}
        self.table.fill([(place, [words[place[0]], f"{compare.clock(place[1])}–{compare.clock(place[2])}",
                                  compare.clock(place[3])], False, "") for place in removal.places])
        self.table.selectRow(0)
        layout.addWidget(self.table, 1)
        note = QLabel(tr("Кнопки открывают короткий кусок файла с этого места. Программа не решает, важно ли "
                         "различие: это решаете вы."))
        note.setObjectName("muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QHBoxLayout()
        buttons.addWidget(_button(tr("Открыть уходящий с этого места"), lambda: self.open("goes"), True))
        buttons.addWidget(_button(tr("Открыть остающийся с этого места"), lambda: self.open("stays"), True))
        buttons.addStretch(1)
        buttons.addWidget(_button(tr("Закрыть"), self.reject))
        layout.addLayout(buttons)

    def open(self, side):
        line = max(0, self.table.currentRow())
        if self.removal.places:
            self.open_at(self.removal, self.removal.places[line], side)


class ReviewDialog(GlassDialog):
    """The last look before anything is sent to the Recycle Bin. rows: (removal, [cells], tone)."""

    def __init__(self, rows, show_differences, parent):
        super().__init__(parent)
        self.show_differences = show_differences
        self.setWindowTitle(tr("Что будет отправлено в Корзину"))
        self.resize(1120, 560)
        layout = QVBoxLayout(self)
        note = QLabel(tr("Пока ничего не удалено. Проверьте список и снимите галочки с тех строк, которые нужно "
                         "оставить."))
        note.setWordWrap(True)
        layout.addWidget(note)
        self.table = CheckTable([tr("Уйдёт в Корзину"), tr("Останется"), tr("Как проверено"), tr("Что различается")],
                                [True, True, False, False])
        self.table.fill([(removal, cells, True, tone) for removal, cells, tone in rows])
        for line, (_, cells, _) in enumerate(rows):
            self.table.hint(line, "\n".join(cells))
        self.table.setColumnWidth(3, 240)
        layout.addWidget(self.table, 1)
        buttons = QHBoxLayout()
        self.differ_button = _button(tr("Показать различия"), self.differ)
        buttons.addWidget(self.differ_button)
        buttons.addStretch(1)
        buttons.addWidget(_button(tr("Отмена, ничего не удалять"), self.reject))
        self.go_button = _button("", self.accept, True)
        buttons.addWidget(self.go_button)
        layout.addLayout(buttons)
        self.table.changed.connect(self.count)
        self.table.itemSelectionChanged.connect(self.count)
        self.table.cellDoubleClicked.connect(lambda *_: self.differ())
        self.count()

    def count(self):
        number = len(self.table.checked())
        self.go_button.setText(tr("Отправить в Корзину ({count})", count=number))
        self.go_button.setEnabled(number > 0)
        self.differ_button.setEnabled(self.current() is not None and bool(self.current().places))

    def current(self):
        line = self.table.currentRow()
        return self.table._keys[line] if 0 <= line < len(self.table._keys) else None

    def differ(self):
        removal = self.current()
        if removal and removal.places:
            self.show_differences(removal, self)

    def chosen(self):
        return self.table.checked()
