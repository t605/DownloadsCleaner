"""The window. Nothing on disk changes until one of the confirm buttons is pressed."""
import os
import sys
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl, Qt
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap
from PySide6.QtWidgets import (QCheckBox, QDialogButtonBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QProgressBar, QPushButton, QStackedWidget, QTabWidget, QVBoxLayout,
                               QWidget)

from core import actions, dupes, folders, names, onkey, paths, scan, state
from core.journal import Journal
from core.recycle import to_recycle_bin
from core.version import VERSION

from .theme import Backdrop, GlassDialog
from .widgets import CheckTable, Worker


def button(text, slot, primary=False):
    result = QPushButton(text)
    if primary:
        result.setObjectName("primary")
    result.clicked.connect(lambda _=False: slot())
    return result


def muted(text=""):
    label = QLabel(text)
    label.setObjectName("muted")
    label.setWordWrap(True)
    return label


def card(*widgets):
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(16, 14, 16, 14)
    for widget in widgets:
        if isinstance(widget, QWidget):
            layout.addWidget(widget, 1 if isinstance(widget, (CheckTable, QPlainTextEdit)) else 0)
        else:
            layout.addLayout(widget)
    return frame


def row(*widgets):
    layout = QHBoxLayout()
    for widget in widgets:
        if widget is None:
            layout.addStretch(1)
        else:
            layout.addWidget(widget)
    return layout


def size_text(size: int) -> str:
    for unit, step in (("ГБ", 1024 ** 3), ("МБ", 1024 ** 2), ("КБ", 1024)):
        if size >= step:
            return f"{size / step:.1f} {unit}"
    return f"{size} Б"


class SettingsDialog(GlassDialog):
    def __init__(self, settings, parent):
        super().__init__(parent)
        self.setWindowTitle("Настройки")
        self.resize(560, 460)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Не трогать совсем (часть имени или маска вроде *.zip), по одному в строке"))
        self.exclusions = QPlainTextEdit("\n".join(settings["exclusions"]))
        layout.addWidget(self.exclusions)
        layout.addWidget(QLabel("Не раскладывать по папкам (часть имени), по одному в строке"))
        self.keep = QPlainTextEdit("\n".join(settings["keep_in_root"]))
        layout.addWidget(self.keep)
        layout.addWidget(muted("Всегда не трогаются: файлы Coursera, exe, desktop.ini и недокачанные файлы."))
        buttons = QDialogButtonBox()
        buttons.addButton("Сохранить", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton("Отмена", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self):
        def lines(box):
            return [line.strip() for line in box.toPlainText().splitlines() if line.strip()]
        return {"exclusions": lines(self.exclusions), "keep_in_root": lines(self.keep)}


class MainWindow(Backdrop):
    def __init__(self, trash=to_recycle_bin):
        super().__init__()
        self.trash = trash
        self.settings = state.load_settings()
        self.items, self.skipped, self.known, self.removals, self.unclear = [], [], {}, [], []
        self.tasks, self.root, self.disk_root, self.journal, self.worker = [], None, None, None, None
        self.unticked, self.ticked = set(), set()
        self.setWindowTitle(f"Очистка загрузок {VERSION}")
        self.resize(1180, 760)
        self._build()
        self._refresh()

    # ---------------- layout

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 16, 18, 14)
        outer.setSpacing(12)

        logo = QLabel()
        icon = paths.asset("logo.ico")
        if icon.exists():
            logo.setPixmap(QIcon(str(icon)).pixmap(44, 44))
        title = QLabel("Очистка загрузок")
        title.setObjectName("title")
        self.mode_normal = QPushButton("Обычный запуск")
        self.mode_disk = QPushButton("На диск OnKey")
        for index, mode in enumerate((self.mode_normal, self.mode_disk)):
            mode.setObjectName("mode")
            mode.setCheckable(True)
            mode.setAutoExclusive(True)
            mode.setMinimumWidth(180)
            mode.clicked.connect(lambda _=False, i=index: self.set_mode(i))
        self.mode_normal.setChecked(True)
        self.settings_button = button("Настройки", self.open_settings)
        outer.addLayout(row(logo, title, None, self.mode_normal, self.mode_disk, self.settings_button))

        self.folder_edit = QLineEdit(self.settings["folder"])
        self.folder_edit.textChanged.connect(self._folder_changed)
        self.folder_button = button("Выбрать папку…", self.choose_folder)
        self.scan_button = button("Сканировать", self.start_scan, primary=True)
        self.disk_edit = QLineEdit(self.settings["disk"])
        self.disk_edit.setPlaceholderText("Диск OnKey или папка на нём")
        self.disk_edit.textChanged.connect(self._folder_changed)
        self.disk_button = button("Выбрать диск…", self.choose_disk)
        self.disk_row = QWidget()
        disk_layout = QHBoxLayout(self.disk_row)
        disk_layout.setContentsMargins(0, 0, 0, 0)
        disk_layout.addWidget(QLabel("Диск:"))
        disk_layout.addWidget(self.disk_edit, 1)
        disk_layout.addWidget(self.disk_button)
        self.last_label = muted()
        first = row(QLabel("Папка:"), self.folder_edit, self.folder_button, self.scan_button)
        first.setStretch(1, 1)
        outer.addWidget(card(first, self.disk_row, self.last_label))

        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_normal())
        self.pages.addWidget(self._build_disk())
        outer.addWidget(self.pages, 1)

        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.hide()
        self.status = muted("Выберите папку и нажмите «Сканировать».")
        outer.addWidget(self.progress)
        outer.addWidget(self.status)
        self.disk_row.hide()

    def _tab(self, *widgets):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.addWidget(card(*widgets))
        return page

    def _build_normal(self):
        self.tabs = QTabWidget()

        self.only_new = QCheckBox("Только новые с прошлого запуска")
        self.only_new.setChecked(True)
        self.only_new.toggled.connect(lambda _: self._refresh())
        self.rename_table = CheckTable(["Было", "Станет (можно исправить)", "Пометка"], [True, True, False], editable=1)
        self.rename_table.edited.connect(self.edit_name)
        self.rename_button = button("Подтвердить переименование", self.do_rename, primary=True)
        self.tabs.addTab(self._tab(row(self.only_new, None), self.rename_table,
                                   row(None, self.rename_button)), "Переименование")

        self.copy_table = CheckTable(["Удалить в Корзину", "Оставить", "Почему"], [True, True, False])
        self.unclear_table = CheckTable(["Файл", "Похожий файл", "Почему оставлены оба"], [True, True, False],
                                        checkable=False)
        self.delete_button = button("Подтвердить удаление", self.do_delete, primary=True)
        self.tabs.addTab(self._tab(self.copy_table, row(None, self.delete_button),
                                   muted("Неясные случаи: программа их не удаляет"), self.unclear_table), "Копии")

        self.move_table = CheckTable(["Что", "В папку", "Пометка"], [True, True, False])
        self.move_button = button("Подтвердить раскладку", self.do_move, primary=True)
        self.tabs.addTab(self._tab(self.move_table, row(None, self.move_button)), "По папкам")

        self.lost_table = CheckTable(["Файл без автора", "Вид"], [True, False])
        self.lost_video = button("Видео → «Под вопросом»", lambda: self.do_no_author("video"), primary=True)
        self.lost_pdf = button("PDF → «Книги для сортировки»", lambda: self.do_no_author("pdf"), primary=True)
        self.tabs.addTab(self._tab(muted("Эти файлы переносятся только этими двумя кнопками."), self.lost_table,
                                   row(None, self.lost_video, self.lost_pdf)), "Без автора")

        self.summary = QPlainTextEdit()
        self.summary.setReadOnly(True)
        self.log_button = button("Открыть журнал", self.open_journal)
        self.tabs.addTab(self._tab(self.summary, row(None, self.log_button)), "Итог")
        for table in (self.rename_table, self.copy_table, self.move_table, self.lost_table):
            table.changed.connect(self._counts)
        return self.tabs

    def _build_disk(self):
        self.disk_info = muted("Выберите диск и нажмите «Сканировать». Копируется всё из папки вместе с подпапками; "
                               "ничего не переносится и не удаляется.")
        self.disk_table = CheckTable(["Файл", "Размер", "Состояние"], [True, False, False])
        self.disk_table.changed.connect(self._counts)
        self.copy_button = button("Подтвердить копирование", self.do_copy, primary=True)
        return self._tab(self.disk_info, self.disk_table, row(None, self.copy_button))

    # ---------------- choosing

    def set_mode(self, index):
        self.pages.setCurrentIndex(index)
        self.disk_row.setVisible(index == 1)
        (self.mode_disk if index else self.mode_normal).setChecked(True)
        self.status.setText("Нажмите «Сканировать».")

    def choose_folder(self):
        chosen = QFileDialog.getExistingDirectory(self, "Папка загрузок", self.folder_edit.text())
        if chosen:
            self.folder_edit.setText(os.path.normpath(chosen))

    def choose_disk(self):
        chosen = QFileDialog.getExistingDirectory(self, "Диск OnKey", self.disk_edit.text())
        if chosen:
            self.disk_edit.setText(os.path.normpath(chosen))

    def _folder_changed(self, _=""):
        """A table made for another folder must not be confirmed."""
        self.items, self.removals, self.unclear, self.tasks, self.skipped = [], [], [], [], []
        self.root = self.disk_root = None
        self.last_label.setText("")
        self._refresh()

    def open_settings(self):
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec():
            self.settings.update(dialog.values())
            state.save_settings(self.settings)
            self._folder_changed()
            self.status.setText("Настройки сохранены. Нажмите «Сканировать».")

    # ---------------- background work

    def busy(self) -> bool:
        return self.worker is not None

    def _start(self, job, done):
        if self.busy():
            return
        self.worker = Worker(job, self)
        self.worker.progress.connect(self._progress)
        self.on_done = done
        self.worker.done.connect(self._work_done)
        self.worker.failed.connect(self._work_failed)
        self.progress.setRange(0, 0)
        self.progress.show()
        self._lock(True)
        self.worker.start()

    def _work_done(self, result):
        self._finish()
        self.on_done(result)

    def _work_failed(self, text):
        self._finish()
        self.status.setText(f"Ошибка: {text}")

    def _finish(self):
        self.worker.wait()
        self.worker = None
        self.progress.hide()
        self._lock(False)

    def _lock(self, locked):
        for widget in (self.folder_edit, self.folder_button, self.disk_edit, self.disk_button, self.scan_button,
                       self.settings_button, self.mode_normal, self.mode_disk, self.pages):
            widget.setEnabled(not locked)

    def _progress(self, text, number, total):
        self.status.setText(text)
        self.progress.setRange(0, max(total, 1))
        self.progress.setValue(number)

    def closeEvent(self, event):
        if self.busy():
            self.status.setText("Идёт работа. Дождитесь окончания и закройте окно.")
            event.ignore()
        else:
            event.accept()

    # ---------------- scanning

    def start_scan(self):
        folder = Path(self.folder_edit.text().strip())
        if not self.folder_edit.text().strip() or not folder.is_dir():
            self.status.setText("Папка не найдена. Нажмите «Выбрать папку…».")
            return
        if self.pages.currentIndex() == 1:
            self._scan_disk(folder)
            return
        self.settings["folder"] = str(folder)
        state.save_settings(self.settings)
        last, processed = state.last_run(folder)
        patterns = list(self.settings["exclusions"])

        def job(progress):
            items, skipped, known = scan.scan(folder, patterns, processed, progress)
            removals, unclear = dupes.find(items, progress)
            return items, skipped, known, removals, unclear

        def done(result):
            self.items, self.skipped, self.known, self.removals, self.unclear = result
            self.root, self.journal = folder, Journal()
            self.unticked, self.ticked = set(), set()
            self.only_new.setChecked(bool(last))
            new = sum(1 for i in self.items if i.new)
            self.last_label.setText(f"Прошлый запуск: {last}. Новых файлов: {new}." if last
                                    else f"Первый запуск для этой папки. Файлов: {new}.")
            self.status.setText("Проверьте таблицы. Ничего ещё не изменено.")
            self._refresh()

        self._start(job, done)

    def _scan_disk(self, source):
        disk_text = self.disk_edit.text().strip()
        problem = onkey.check_folders(source, Path(disk_text)) if disk_text else "Выберите диск."
        if problem:
            self.status.setText(problem)
            return
        disk = Path(disk_text)
        self.settings.update(folder=str(source), disk=str(disk))
        state.save_settings(self.settings)
        patterns = list(self.settings["exclusions"])

        def done(result):
            self.tasks, fs = result
            self.root, self.disk_root, self.journal = source, disk, Journal()
            labels = {"copy": "будет скопирован", "present": "уже на диске", "elsewhere": "уже на диске",
                      "conflict": "пропуск", "too_big": "пропуск"}
            shown = [t for t in self.tasks if t.status != "present"]
            self.disk_table.fill([(t, [t.relative, size_text(t.size), t.note or labels[t.status]], t.status == "copy",
                                   "good" if t.status == "copy" else "warn") for t in shown])
            need = sum(t.size for t in self.tasks if t.status == "copy")
            free = onkey.free_space(disk)
            present = sum(1 for t in self.tasks if t.status in ("present", "elsewhere"))
            text = (f"Файловая система: {fs or 'не определена'}. Уже на диске: {present}. "
                    f"Нужно скопировать: {size_text(need)}, свободно: {size_text(free)}.")
            if fs.upper() == "FAT32":
                text += " Это FAT32: файлы больше 4 ГБ на такой диск не поместятся."
            if need > free:
                text += " Места не хватает: снимите часть галочек."
            self.disk_info.setText(text)
            self.status.setText("Проверьте список. Ничего ещё не скопировано.")
            self._counts()

        self._start(lambda progress: onkey.compare(source, disk, patterns, progress=progress), done)

    # ---------------- tables

    def live(self):
        return [i for i in self.items if not i.gone]

    def _refresh(self):
        if not self.root:
            for table in (self.rename_table, self.copy_table, self.unclear_table, self.move_table,
                          self.lost_table, self.disk_table):
                table.fill([])
            self.summary.setPlainText("")
            self._counts()
            return
        if self.pages.currentIndex() == 1:
            return
        media = [i for i in self.live() if i.kind != "other"]
        shown = [i for i in media if (i.new or not self.only_new.isChecked())
                 and (i.proposed != i.name or not i.author)]
        targets = [i.proposed.lower() for i in shown if i.proposed != i.name
                   and not any(r.remove is i and not r.keep.gone for r in self.removals)]
        pending = [r for r in self.removals if not r.remove.gone and not r.keep.gone]
        copies = {id(r.remove) for r in pending}
        lines = []
        for item in shown:
            note, tone = item.note, "warn" if not item.author or "проверьте" in item.note else ""
            changes = item.proposed != item.name
            copy = id(item) in copies
            guess = "проверьте" in item.note
            if copy:
                note, tone = "это копия, сначала вкладка «Копии»", "warn"
            elif changes and (targets.count(item.proposed.lower()) > 1
                              or actions.taken(item.path, item.path.with_name(item.proposed))):
                note, tone = "имя занято, будет пропущен", "warn"
            ticked = changes and not copy and (("r", id(item)) in self.ticked
                                               or not guess and ("r", id(item)) not in self.unticked)
            lines.append((item, [item.name, item.proposed, note], ticked, tone))
        self.rename_table.fill(lines)

        self.copy_table.fill([(r, [f"{r.remove.name}  ({size_text(r.remove.size)})",
                                   f"{r.keep.name}  ({size_text(r.keep.size)})", r.reason],
                               ("d", id(r.remove)) not in self.unticked, "") for r in pending])
        self.unclear_table.fill([(None, [a.name, b.name, why], False, "warn")
                                 for a, b, why in self.unclear if not a.gone and not b.gone])

        lines = []
        for move in folders.plan(self.root, self.items, self.settings["exclusions"], self.settings["keep_in_root"],
                                 self.known):
            copy = move.item is not None and id(move.item) in copies
            what = move.source.name if move.item else f"[папка курса] {move.source.name}"
            guess = move.item is not None and "проверьте" in move.item.note
            note = "это копия, сначала вкладка «Копии»" if copy else \
                "автор угадан по тексту, проверьте" if guess else \
                "имя ещё не изменено" if move.item and move.item.proposed != move.item.name else \
                "новая папка" if move.new_folder else ""
            key = ("m", str(move.source))
            ticked = not copy and (key in self.ticked or not guess and key not in self.unticked)
            lines.append((move, [what, move.folder, note], ticked,
                          "warn" if copy or guess or note == "имя ещё не изменено" else ""))
        self.move_table.fill(lines)

        kept = [names.norm(p) for p in self.settings["keep_in_root"] if names.norm(p)]
        lost = [i for i in media if not i.author and not any(p in names.norm(i.name) for p in kept)]
        self.lost_table.fill([(i, [i.name, "видео" if i.kind == "video" else "PDF"],
                               id(i) not in copies and ("n", id(i)) not in self.unticked, "") for i in lost])
        self._summary()
        self._counts()

    def _remember_ticks(self):
        """So that the ticks a person removed stay removed after the tables are redrawn."""
        for table, key_of in ((self.rename_table, lambda i: ("r", id(i)) if i.proposed != i.name else None),
                              (self.copy_table, lambda r: ("d", id(r.remove))),
                              (self.move_table, lambda m: ("m", str(m.source))),
                              (self.lost_table, lambda i: ("n", id(i)))):
            ticked = {id(k) for k in table.checked()}
            for k in table._keys:
                key = key_of(k)
                if not key:
                    continue
                if id(k) in ticked:
                    self.unticked.discard(key)
                    self.ticked.add(key)
                else:
                    self.ticked.discard(key)
                    # a row the program itself left unticked (a copy) is not the person's choice
                    if not (key[0] in "rm" and self._is_copy(k)):
                        self.unticked.add(key)

    def _is_copy(self, row_key) -> bool:
        item = getattr(row_key, "item", row_key)
        return any(r.remove is item and not r.keep.gone and not r.remove.gone for r in self.removals)

    def _counts(self):
        for table, control, text in ((self.rename_table, self.rename_button, "Подтвердить переименование"),
                                     (self.copy_table, self.delete_button, "Подтвердить удаление"),
                                     (self.move_table, self.move_button, "Подтвердить раскладку"),
                                     (self.disk_table, self.copy_button, "Подтвердить копирование")):
            number = len(table.checked())
            control.setText(f"{text} ({number})")
            control.setEnabled(number > 0)
        kinds = [i.kind for i in self.lost_table.checked()]
        for control, kind, text in ((self.lost_video, "video", "Видео → «Под вопросом»"),
                                    (self.lost_pdf, "pdf", "PDF → «Книги для сортировки»")):
            control.setText(f"{text} ({kinds.count(kind)})")
            control.setEnabled(kind in kinds)

    def edit_name(self, item, text):
        self._remember_ticks()
        suffix = item.path.suffix
        stem = text[:-len(suffix)] if suffix and text.lower().endswith(suffix.lower()) else text
        if item.kind != "other" and names.sanitize(stem):
            new = names.sanitize(stem) + suffix.lower()
            item.proposed = item.name if new == item.name else new
            item.author = names.parse_final(item.proposed, item.kind, self.known)
            item.note = "исправлено вами" if item.author else "автор не найден"
            self.unticked.discard(("r", id(item)))
            self.ticked.add(("r", id(item)))
        # redraw after the editor has closed
        QTimer.singleShot(0, self._refresh)

    # ---------------- the confirm buttons

    def _after_action(self, text):
        state.remember(self.root, self.items)
        self._refresh()
        skipped = len(self.journal.skipped())
        self.status.setText(text + (f" Пропущено всего: {skipped}, причины на вкладке «Итог»." if skipped else ""))

    def do_rename(self):
        chosen = self.rename_table.checked()
        self._remember_ticks()
        done = sum(actions.rename(i, i.proposed, self.journal) for i in chosen if i.proposed != i.name)
        self._after_action(f"Переименовано: {done}.")

    def do_delete(self):
        chosen = self.copy_table.checked()
        self._remember_ticks()
        done = sum(actions.remove(r, self.journal, self.trash) for r in chosen)
        self._after_action(f"Удалено в Корзину: {done}.")

    def do_move(self):
        chosen = self.move_table.checked()
        self._remember_ticks()
        # files first: a course folder moving must not change where a file is
        done = sum(actions.move(m, self.root, self.journal)
                   for m in sorted(chosen, key=lambda m: m.item is None))
        self._after_action(f"Перемещено: {done}.")

    def do_no_author(self, kind):
        chosen = [i for i in self.lost_table.checked() if i.kind == kind]
        self._remember_ticks()
        planned = folders.plan_no_author(self.root, chosen, kind, self.settings["keep_in_root"])
        done = sum(actions.move(m, self.root, self.journal) for m in planned)
        self._after_action(f"Перемещено: {done}.")

    def do_copy(self):
        chosen = [t for t in self.disk_table.checked() if t.status == "copy"]
        if not chosen:
            self.status.setText("Отмечены только файлы, которые копировать нельзя.")
            return
        if sum(t.size for t in chosen) > onkey.free_space(self.disk_root):
            self.status.setText("На диске не хватает места. Снимите часть галочек.")
            return
        source, disk, journal = self.root, self.disk_root, self.journal

        def job(progress):
            copied = 0
            for number, task in enumerate(chosen):
                progress(f"Копирую: {task.relative}", number, len(chosen))
                copied += onkey.copy_one(source, disk, task, journal)
            return copied

        def done(copied):
            self.disk_table.fill([])
            self.disk_info.setText(f"Скопировано: {copied} из {len(chosen)}. Пропущено: {len(chosen) - copied}. "
                                   f"Журнал: {journal.path}")
            self.status.setText("Готово. Чтобы проверить, нажмите «Сканировать» ещё раз.")

        self._start(job, done)

    # ---------------- result

    def _summary(self):
        journal = self.journal
        lines = [f"Переименовано: {journal.count('переименование')}",
                 f"Перемещено файлов: {journal.count('перемещение')}",
                 f"Перемещено папок курсов: {journal.count('перемещение папки курса')}",
                 f"Удалено в Корзину: {journal.count('удаление копии')}"]
        lost = [i.name for i in self.live() if i.kind != "other" and not i.author]
        lines += ["", f"Без автора: {len(lost)}"] + [f"  {name}" for name in lost]
        moved_lost = [w for a, w, n, ok, _ in journal.results
                      if ok and a == "перемещение" and n.split(os.sep)[0] in (scan.NO_AUTHOR_VIDEO, scan.NO_AUTHOR_PDF)]
        if moved_lost:
            lines += ["", f"Без автора, перенесены в отдельные папки: {len(moved_lost)}"] + [f"  {n}" for n in moved_lost]
        skipped = journal.skipped()
        if skipped:
            lines += ["", f"Пропущено: {len(skipped)}"] + [f"  {was}: {reason}" for _, was, _, _, reason in skipped]
        unclear = [(a, b, why) for a, b, why in self.unclear if not a.gone and not b.gone]
        if unclear:
            lines += ["", f"Неясные копии, оставлены оба файла: {len(unclear)}"]
            lines += [f"  {a.name}  и  {b.name}: {why}" for a, b, why in unclear]
        lines += ["", f"Не тронуто по правилам и исключениям: {len(self.skipped)}"]
        lines += [f"  {name}" for name in self.skipped]
        lines += ["", f"Журнал: {journal.path if journal.results else 'появится после первого действия'}"]
        self.summary.setPlainText("\n".join(lines))

    def open_journal(self):
        target = self.journal.path if self.journal and self.journal.path.exists() else paths.data_dir()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))
