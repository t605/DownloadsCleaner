"""The window. Nothing on disk changes until one of the confirm buttons is pressed."""
import os
from collections import Counter
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl, Qt, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QMessageBox, QCheckBox, QDialogButtonBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QProgressBar, QPushButton, QStackedWidget, QTabWidget, QVBoxLayout,
                               QWidget)

from core import i18n
from core.i18n import tr
from core import actions, cancel, clips, compare, content, dupes, expand, folders, log, names, onkey, paths, scan, state, typos
from core import meta
from core.journal import Journal
from core.recycle import no_recycle_bin, to_recycle_bin
from core.version import VERSION

from .language import apply_language, language_box
from .review import DifferDialog, ReviewDialog
from .theme import WARN, Backdrop, GlassDialog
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
    for unit, step in ((tr("ГБ"), 1024 ** 3), (tr("МБ"), 1024 ** 2), (tr("КБ"), 1024)):
        if size >= step:
            return f"{size / step:.1f} {tr(unit)}"
    return f"{size} {tr('Б')}"


class SettingsDialog(GlassDialog):
    def __init__(self, settings, parent):
        super().__init__(parent)
        self.setWindowTitle(tr("Настройки"))
        self.resize(560, 460)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr("Не трогать совсем (часть имени или маска вроде *.zip), по одному в строке")))
        self.exclusions = QPlainTextEdit("\n".join(settings["exclusions"]))
        layout.addWidget(self.exclusions)
        layout.addWidget(QLabel(tr("Не раскладывать по папкам (часть имени), по одному в строке")))
        self.keep = QPlainTextEdit("\n".join(settings["keep_in_root"]))
        layout.addWidget(self.keep)
        layout.addWidget(muted(tr("Всегда не трогаются: файлы Coursera, exe, desktop.ini и недокачанные файлы.")))
        buttons = QDialogButtonBox()
        buttons.addButton(tr("Сохранить"), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(tr("Отмена"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self):
        def lines(box):
            return [line.strip() for line in box.toPlainText().splitlines() if line.strip()]
        return {"exclusions": lines(self.exclusions), "keep_in_root": lines(self.keep)}


class MainWindow(Backdrop):
    language_changed = Signal()  # main.py then builds the window again

    def __init__(self, trash=to_recycle_bin, reader=None, confirm=None, auto=False, review=None, opener=None):
        """auto: the program as the person starts it. It scans at once and reads the videos itself."""
        super().__init__()
        self.auto = auto
        self.trash = trash
        self.reader = reader or content.Reader()
        asked = confirm or self._ask

        def confirm_logged(text):
            answer = asked(text)
            log.write(f"question: {text} | answer: {answer}")
            return answer

        self.confirm = confirm_logged
        self.review = review or self._review   # the list shown before anything goes to the Recycle Bin
        self.opener = opener or (lambda path: QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))))
        self.settings = state.load_settings()
        log.write(f"window opened | folder: {self.settings['folder']} | disk: {self.settings['disk']} | "
                  f"language: {self.settings['language']} | exclusions: {self.settings['exclusions']} | "
                  f"keep in root: {self.settings['keep_in_root']}")
        self.logged, self.warned = "", False
        apply_language(self.settings["language"])
        self.items, self.skipped, self.known, self.removals, self.unclear = [], [], {}, [], []
        self.tasks, self.root, self.disk_root, self.journal, self.worker = [], None, None, None, None
        self.failed_steps = []   # checks of the last scan that ended in an error
        self.ticked = set()  # only what the person ticked: the program itself never ticks a box
        self.setWindowTitle(tr("Очистка загрузок {version}", version=VERSION))
        self.resize(1180, 760)
        self.stop_requested = False
        self.locked = False  # the settings file exists but cannot be read: nothing is scanned
        self.acting = False  # files are being changed in the window's own thread
        self._build()
        self._refresh()
        self._report_damaged()

    # ---------------- layout

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 16, 18, 14)
        outer.setSpacing(12)

        logo = QLabel()
        icon = paths.asset("logo.ico")
        if icon.exists():
            logo.setPixmap(QIcon(str(icon)).pixmap(44, 44))
        title = QLabel(tr("Очистка загрузок"))
        title.setObjectName("title")
        self.mode_normal = QPushButton(tr("Обычный запуск"))
        self.mode_disk = QPushButton(tr("На диск OnKey"))
        for index, mode in enumerate((self.mode_normal, self.mode_disk)):
            mode.setObjectName("mode")
            mode.setCheckable(True)
            mode.setAutoExclusive(True)
            mode.setMinimumWidth(180)
            mode.clicked.connect(lambda _=False, i=index: self.set_mode(i))
        self.mode_normal.setChecked(True)
        self.journal_button = button(tr("Журнал"), self.open_journal)  # never locked: also during work
        self.settings_button = button(tr("Настройки"), self.open_settings)
        self.language = language_box(self.choose_language)
        outer.addLayout(row(logo, title, None, self.mode_normal, self.mode_disk, self.journal_button, self.settings_button,
                            self.language))

        self.folder_edit = QLineEdit(self.settings["folder"])
        self.folder_edit.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.folder_edit.textChanged.connect(self._folder_changed)
        self.folder_edit.returnPressed.connect(self.start_scan)
        self.folder_button = button(tr("Выбрать папку…"), self.choose_folder)
        self.scan_button = button(tr("Сканировать"), self.start_scan, primary=True)
        self.disk_edit = QLineEdit(self.settings["disk"])
        self.disk_edit.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.disk_edit.setPlaceholderText(tr("Диск OnKey или папка на нём"))
        self.disk_edit.textChanged.connect(self._folder_changed)
        self.disk_edit.returnPressed.connect(self.start_scan)
        QShortcut(QKeySequence("F5"), self, self.start_scan)
        self.disk_button = button(tr("Выбрать диск…"), self.choose_disk)
        self.disk_row = QWidget()
        disk_layout = QHBoxLayout(self.disk_row)
        disk_layout.setContentsMargins(0, 0, 0, 0)
        disk_label = QLabel(tr("Диск:"))
        disk_label.setBuddy(self.disk_edit)
        disk_layout.addWidget(disk_label)
        disk_layout.addWidget(self.disk_edit, 1)
        disk_layout.addWidget(self.disk_button)
        self.last_label = muted()
        folder_label = QLabel(tr("Папка:"))
        folder_label.setBuddy(self.folder_edit)
        first = row(folder_label, self.folder_edit, self.folder_button, self.scan_button)
        first.setStretch(1, 1)
        self.folder_edit.setAccessibleName(tr("Папка загрузок"))
        self.disk_edit.setAccessibleName(tr("Диск OnKey"))
        self.language.setAccessibleName(tr("Язык"))
        self.warning = muted()
        self.warning.setStyleSheet(f"color: {WARN};")
        self.warning.hide()
        outer.addWidget(card(first, self.disk_row, self.last_label, self.warning))

        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_normal())
        self.pages.addWidget(self._build_disk())
        outer.addWidget(self.pages, 1)

        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.hide()
        self.status = muted(tr("Выберите папку и нажмите «Сканировать»."))
        self.stop_button = button(tr("Остановить"), self.stop)
        self.stop_button.hide()
        outer.addLayout(row(None, self.stop_button))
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

        self.only_new = QCheckBox(tr("Только новые с прошлого запуска"))
        self.only_new.toggled.connect(lambda _: self._show_again())
        self.rename_table = CheckTable([tr("Было"), tr("Станет (можно исправить)"), tr("Пометка")], [True, True, False], editable=1)
        self.rename_table.edited.connect(self.edit_name)
        self.rename_button = button(tr("Подтвердить переименование"), self.do_rename, primary=True)
        self.read_button = button(tr("Прочитать названия из файлов"), self.read_videos)
        self.read_button.setToolTip(tr("Читает название из самого файла: кадры и речь видео, первую страницу "
                                       "PDF. Чтобы прочитать определённые файлы, отметьте их."))
        self.tabs.addTab(self._tab(row(self.only_new, None, self.read_button),
                                   row(self.rename_table.select_all, None), self.rename_table,
                                   row(None, self.rename_button)), tr("Переименование"))

        self.copy_table = CheckTable([tr("Удалить в Корзину"), tr("Оставить"), tr("Почему"), tr("Что различается")],
                                     [True, True, False, False])
        self.unclear_table = CheckTable([tr("Файл"), tr("Похожий файл"), tr("Почему оставлены оба")], [True, True, False],
                                        checkable=False)
        self.delete_button = button(tr("Подтвердить удаление"), self.do_delete, primary=True)
        self.differ_button = button(tr("Показать различия"), self.show_differences)
        self.differ_button.setEnabled(False)
        self.copy_table.itemSelectionChanged.connect(self._can_differ)
        self.copy_table.cellDoubleClicked.connect(lambda *_: self.show_differences())
        self.tabs.addTab(self._tab(muted(tr("Копии не стираются: они уходят в Корзину, откуда их можно вернуть.")),
                                   row(self.copy_table.select_all, None), self.copy_table,
                                   row(self.differ_button, None, self.delete_button),
                                   muted(tr("Похожие пары, где остаются оба файла")), self.unclear_table), tr("Копии"))

        self.move_table = CheckTable([tr("Что"), tr("В папку"), tr("Пометка")], [True, True, False])
        self.move_button = button(tr("Подтвердить раскладку"), self.do_move, primary=True)
        self.tabs.addTab(self._tab(row(self.move_table.select_all, None), self.move_table,
                                   row(None, self.move_button)), tr("По папкам"))

        self.lost_table = CheckTable([tr("Файл без автора"), tr("Вид")], [True, False])
        self.lost_video = button(tr("Видео → «Под вопросом»"), lambda: self.do_no_author("video"), primary=True)
        self.lost_pdf = button(tr("PDF → «Книги для сортировки»"), lambda: self.do_no_author("pdf"), primary=True)
        self.tabs.addTab(self._tab(muted(tr("Эти файлы переносятся только этими двумя кнопками.")),
                                   row(self.lost_table.select_all, None), self.lost_table,
                                   row(None, self.lost_video, self.lost_pdf)), tr("Без автора"))

        self.summary = QPlainTextEdit()
        self.summary.setReadOnly(True)
        if i18n.is_rtl():
            option = self.summary.document().defaultTextOption()
            option.setTextDirection(Qt.LayoutDirection.RightToLeft)
            option.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
            self.summary.document().setDefaultTextOption(option)
        self.log_button = button(tr("Открыть журнал"), self.open_journal)
        self.tabs.addTab(self._tab(self.summary, row(None, self.log_button)), tr("Итог"))
        for table, name in ((self.rename_table, tr("Переименование")), (self.copy_table, tr("Копии")),
                            (self.unclear_table, tr("Копии")), (self.move_table, tr("По папкам")),
                            (self.lost_table, tr("Без автора"))):
            table.setAccessibleName(name)
        for table in (self.rename_table, self.copy_table, self.move_table, self.lost_table):
            table.changed.connect(self._counts)
        return self.tabs

    def _disk_hint(self):
        return tr("Выберите диск и нажмите «Сканировать». Копируется папка вместе с подпапками, кроме того, что "
                  "пропускается по правилам; ничего не переносится и не удаляется.")

    def _build_disk(self):
        self.disk_info = muted(self._disk_hint())
        self.disk_table = CheckTable([tr("Файл"), tr("Размер"), tr("Состояние")], [True, False, False])
        self.disk_table.changed.connect(self._counts)
        self.copy_button = button(tr("Подтвердить копирование"), self.do_copy, primary=True)
        return self._tab(self.disk_info, row(self.disk_table.select_all, None), self.disk_table,
                         row(None, self.copy_button))

    # ---------------- choosing

    def say(self, text, warn=False):
        if text != self.logged:  # every message and every step of the work, once
            log.write(f"status: {text}")
            self.logged = text
        self.warned = warn
        self.status.setStyleSheet(f"color: {WARN};" if warn else "")
        self.status.setText(text)

    def _unlock(self) -> bool:
        """Reads the settings again if they were busy. False while they still cannot be read."""
        if not self.locked:
            return True
        typed = self.folder_edit.text()
        self.settings = state.load_settings()
        self.locked = False
        self.warning.hide()
        self._report_damaged()
        if self.locked:
            self.say(self.warning.text(), True)
            return False
        if typed == state.DEFAULTS["folder"]:  # show the saved folders, not the stand-ins
            self.folder_edit.setText(self.settings["folder"])
        if not self.disk_edit.text():
            self.disk_edit.setText(self.settings["disk"])
        return True

    def _report_damaged(self):
        found = state.take_damaged()
        self.locked = state.is_locked("settings.json")
        if self.locked:
            self.warning.setText(tr("Файл настроек не удалось прочитать: возможно, он занят другой программой. "
                                    "Пока он не прочитан, сканирование не запускается."))
            self.warning.show()
        elif "settings.json" in found:
            self.warning.setText(tr("Файл настроек был повреждён и сохранён как settings.json.bad. "
                                    "Проверьте «Настройки»: исключения могли потеряться."))
            self.warning.show()

    def set_mode(self, index):
        self.pages.setCurrentIndex(index)
        self.disk_row.setVisible(index == 1)
        (self.mode_disk if index else self.mode_normal).setChecked(True)
        self.say(tr("Нажмите «Сканировать»."))

    def choose_folder(self):
        chosen = QFileDialog.getExistingDirectory(self, tr("Папка загрузок"), self.folder_edit.text())
        if chosen:
            self.folder_edit.setText(os.path.normpath(chosen))

    def choose_disk(self):
        chosen = QFileDialog.getExistingDirectory(self, tr("Диск OnKey"), self.disk_edit.text())
        if chosen:
            self.disk_edit.setText(os.path.normpath(chosen))

    def _folder_changed(self, _=""):
        """A table made for another folder must not be confirmed."""
        self.items, self.removals, self.unclear, self.tasks, self.skipped = [], [], [], [], []
        self.root = self.disk_root = None
        self.last_label.setText("")
        self.disk_info.setText(self._disk_hint())
        self.disk_info.setToolTip("")
        self._refresh()

    def choose_language(self, code):
        if self.busy() or code == i18n.language():
            return
        self.settings["language"] = code
        state.save_settings(self.settings)
        apply_language(code)
        self.language_changed.emit()

    def open_settings(self):
        if not self._unlock():  # nothing typed here could be saved
            return
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec():
            self.settings.update(dialog.values())
            state.save_settings(self.settings)
            self._folder_changed()
            self.warning.hide()
            self.say(tr("Настройки сохранены. Нажмите «Сканировать»."))

    # ---------------- background work

    def busy(self) -> bool:
        return self.worker is not None or self.acting

    def _start(self, job, done, stopped=None, step=None):
        if self.busy():
            return
        cancel.clear()
        self.stop_requested = False
        self.worker = Worker(job, self)
        self.worker.progress.connect(self._progress)
        self.on_done, self.on_stopped, self.on_step = done, stopped, step
        self.worker.done.connect(self._work_done)
        self.worker.failed.connect(self._work_failed)
        self.worker.stopped.connect(self._work_stopped)
        self.stop_button.setEnabled(True)
        self.stop_button.show()
        self.progress.setRange(0, 0)
        self.progress.show()
        self._lock(True)
        self.worker.start()

    def _work_done(self, result):
        self._finish()
        self.on_done(result)

    def _work_failed(self, text):
        self._finish()
        self.say(tr("Ошибка: {text}. Подробности в журнале: кнопка «Журнал».", text=text), True)

    def _work_stopped(self):
        self._finish()
        if self.on_stopped:
            self.on_stopped()
        else:
            self.say(tr("Остановлено. Ничего не изменено."), True)

    def stop(self):
        if self.busy():
            self.stop_requested = True
            cancel.request()
            self.stop_button.setEnabled(False)
            self.say(tr("Останавливаю…"))

    def _finish(self):
        self.worker.wait()
        self.worker = None
        self.progress.hide()
        self.stop_button.hide()
        cancel.clear()
        self._lock(False)

    def _lock(self, locked):
        for widget in (self.folder_edit, self.folder_button, self.disk_edit, self.disk_button, self.scan_button,
                       self.settings_button, self.mode_normal, self.mode_disk, self.language, self.pages):
            widget.setEnabled(not locked)

    def _progress(self, text, number, total):
        if self.worker and self.on_step:
            self.on_step()
        if self.stop_button.isEnabled():
            self.say(text)
        self.progress.setRange(0, max(total, 1))
        self.progress.setValue(number)

    def closeEvent(self, event):
        if self.busy():
            self.say(tr("Идёт работа. Дождитесь окончания или нажмите «Остановить»."), True)
            event.ignore()
        else:
            event.accept()

    # ---------------- scanning

    def start_scan(self):
        if self.busy():  # F5 and Enter work from the keyboard even while something runs
            return
        if not self._unlock():
            return
        folder = Path(self.folder_edit.text().strip())
        if not self.folder_edit.text().strip() or not folder.is_dir():
            self.say(tr("Папка не найдена. Нажмите «Выбрать папку…»."), True)
            return
        if self.pages.currentIndex() == 1:
            self._scan_disk(folder)
            return
        self.settings["folder"] = str(folder)
        state.save_settings(self.settings)
        self._folder_changed()
        last, processed = state.last_run(folder)
        patterns = list(self.settings["exclusions"])

        self.failed_steps = []
        log.write(f"scan started: {folder}")

        def job(progress):
            failed = []

            def step(name, action, otherwise=None):
                try:
                    return action()
                except Exception:  # the names and the other checks are still shown
                    log.error(f"step failed: {name}")
                    failed.append(name)
                    return otherwise

            items, skipped, known = scan.scan(folder, patterns, processed, progress)
            inner, others, left = scan.below(folder, patterns, known, processed, progress)
            log.write(f"read: {len(items)} files at the top, {len(inner)} in folders, {len(others)} only compared")
            pairs = []  # read from start to end after the tables are shown
            removals, unclear = step(tr("сверка копий"),
                                     lambda: dupes.find(items, progress, inner + others, later=pairs), ([], []))
            items, skipped = items + inner, skipped + left
            step(tr("исправление опечаток"), lambda: typos.fix(items))
            step(tr("полные названия"), lambda: expand.fix(items))
            step(tr("серии"), lambda: folders.unify(folder, items))
            step(tr("имена копий"), lambda: scan.name_copies(removals, items))

            def check_files():
                for number, item in enumerate(items):
                    cancel.check()
                    progress(tr("Читаю: {name}", name=item.name), number, len(items))
                    item.broken = meta.broken(item)

            step(tr("проверка файлов"), check_files)
            self.failed_steps = failed
            return items, skipped, known, removals, unclear, pairs

        def done(result):
            self.items, self.skipped, self.known, self.removals, self.unclear, pairs = result
            self._log_found()
            self.root, self.journal = folder, Journal()
            self.ticked = set()
            new = sum(1 for i in self.items if i.new)
            self.last_label.setText(tr("Прошлый запуск: {last}. Новых файлов: {new}.", last=last, new=new) if last
                                    else tr("Первый запуск для этой папки. Файлов: {new}.", new=new))
            self._apply_read_before()
            self.say(tr("Проверьте таблицы. Ничего ещё не изменено."))
            if no_recycle_bin(folder):
                self.say(tr("На этом диске нет Корзины: Windows спросит, удалить ли навсегда. "
                            "Чтобы сохранить файл, отвечайте «Нет»."), True)
            self._report_failed_steps()
            self._report_damaged()
            self._refresh()
            broken = sum(1 for i in self.items if i.broken)
            if broken:
                self.say(tr("Пустые или не открывающиеся файлы: {count}. Проверьте таблицы: они в начале «Переименования».",
                            count=broken), True)
            if pairs:
                self._check_whole(pairs)
            elif self.auto:  # the names must be there without pressing anything else; nothing is renamed
                self.read_videos(asked=False)

        self._start(job, done)

    def _check_whole(self, pairs):
        """The second step of a scan: pairs that may be one recording are compared from start to end. It can
        take long; the names are already on the screen, and "Stop" keeps what is already compared."""
        total, left = len(pairs), list(pairs)
        removals, unclear = list(self.removals), list(self.unclear)
        before = len(removals)
        warning = self.status.text() if self.warned else ""  # what the scan said must still be read

        def job(progress):
            dupes.verify(left, removals, unclear, progress)

        def take():
            self._remember_ticks()
            self.removals, self.unclear = removals, unclear
            scan.name_copies(removals[before:], self.items)
            for removal in removals[before:]:
                log.write(f"copy: {removal.remove.shown} | stays: {removal.keep.shown} | {removal.reason} | "
                          f"{dupes.differs(removal)}")
            self._refresh()

        def done(_):
            take()
            if warning:
                self.say(warning, True)
            else:
                self.say(tr("Записи сверены целиком, пар: {count}. Ничего ещё не изменено.", count=total))
            if self.auto:
                self.read_videos(asked=False)

        def stopped():
            unclear.extend((a, b, tr("ещё не сверены целиком")) for a, b in left)
            take()
            self.say(tr("Сверка остановлена, осталось пар: {count}. Они сверятся при следующем сканировании. "
                        "Ничего не изменено.", count=len(left)), True)

        self._start(job, done, stopped)

    def _log_found(self):
        lines = [f"file: {i.shown} | {i.size} bytes | new name: {i.proposed} | author: {i.author} | {i.note}"
                 for i in self.items]
        lines += [f"copy: {r.remove.shown} | stays: {r.keep.shown} | {r.reason}" for r in self.removals]
        lines += [f"both stay: {a.shown} | {b.shown} | {why}" for a, b, why in self.unclear]
        lines += [f"skipped: {name}" for name in self.skipped]
        log.write("scan result\n" + "\n".join(lines))

    def _report_failed_steps(self):
        if self.failed_steps:
            self.say(tr("Не выполнено: {steps}. Остальное готово. Подробности в журнале: кнопка «Журнал».",
                        steps=", ".join(self.failed_steps)), True)

    def scan_on_open(self):
        if not self.locked and Path(self.folder_edit.text().strip()).is_dir():
            self.start_scan()

    def _scan_disk(self, source):
        disk_text = self.disk_edit.text().strip()
        problem = onkey.check_folders(source, Path(disk_text)) if disk_text else tr("Выберите диск.")
        if problem:
            self.say(problem, True)
            return
        disk = Path(disk_text)
        self.settings.update(folder=str(source), disk=str(disk))
        state.save_settings(self.settings)
        patterns = list(self.settings["exclusions"])

        self._folder_changed()
        left = []

        def job(progress):
            tasks, fs = onkey.compare(source, disk, patterns, progress=progress, left=left)
            return tasks, fs, onkey.free_space(disk)

        def done(result):
            self.tasks, fs, free = result
            self.root, self.disk_root, self.journal = source, disk, Journal()
            unreadable = [t for t in self.tasks if t.status == "unreadable"]
            for task in unreadable:
                self.journal.write("копирование", task.relative, "", False, task.note)
            labels = {"copy": tr("будет скопирован"), "present": tr("уже на диске"), "elsewhere": tr("уже на диске"),
                      "conflict": tr("пропуск"), "too_big": tr("пропуск"), "unreadable": tr("пропуск")}
            shown = [t for t in self.tasks if t.status != "present"]
            self.disk_table.fill([(t, [t.relative, size_text(t.size), t.note or labels[t.status]], False,
                                   "good" if t.status == "copy" else "warn") for t in shown],
                                 lambda t: t.status == "copy")
            self.disk_table.empty = tr("Всё уже есть на диске.")
            need = sum(t.size for t in self.tasks if t.status == "copy")
            present = sum(1 for t in self.tasks if t.status in ("present", "elsewhere"))
            text = tr("Файловая система: {fs}. Уже на диске: {present}. Нужно скопировать: {need}, свободно: {free}.",
                      fs=fs or tr("не определена"), present=present, need=size_text(need), free=size_text(free))
            if fs.upper() == "FAT32":
                text += tr(" Это FAT32: файлы больше 4 ГБ на такой диск не поместятся.")
            if need > free:
                text += tr(" Места не хватает: снимите часть галочек.")
            if unreadable:
                text += tr(" Не удалось прочитать: {count}.", count=len(unreadable))
            if left:
                text += tr(" Пропущено по правилам: {count}.", count=len(left))
            self.disk_info.setText(text)
            self.disk_info.setToolTip("\n".join(left[:40]))
            self.say(tr("Проверьте список. Ничего ещё не скопировано."))
            self._counts()

        self._start(job, done)

    # ---------------- reading the videos themselves

    def _ask(self, text) -> bool:
        box = QMessageBox(QMessageBox.Icon.Question, tr("Очистка загрузок"), text, parent=self)
        yes = box.addButton(tr("Скачать"), QMessageBox.ButtonRole.AcceptRole)  # our own words in all languages
        box.addButton(tr("Не сейчас"), QMessageBox.ButtonRole.RejectRole)
        box.exec()
        return box.clickedButton() is yes

    def _taken(self, item):
        def taken(name):
            return any(other is not item and other.proposed.lower() == name.lower() and other.below == item.below
                       for other in self.live()) \
                or actions.taken(item.path, item.path.with_name(name))
        return taken

    def _apply_read_before(self):
        cache = content.cached()
        for item in self.items:
            found = content.recall(cache, item) if content.wants_reading(item) else None
            if found:
                content.apply(item, found, self._taken(item))
        scan.name_copies(self.removals, self.items)

    def unread(self):
        """Files whose names say little and that have not been read yet."""
        return [i for i in self.live() if content.wants_reading(i) and not i.seen]

    def to_read(self):
        """What the button reads: the ticked files, even ones read before; with no tick, all not read yet."""
        ticked = [i for i in self.rename_table.checked() if i.kind in ("video", "pdf") and not i.gone]
        return ticked or self.unread()

    def read_videos(self, *_, asked=True):
        """asked: the button was pressed. Otherwise the scan goes on to read by itself."""
        chosen = self.to_read() if asked else self.unread()
        if self.busy():
            return
        if not chosen:
            if asked:
                self.say(tr("Читать нечего. Отметьте видео или PDF, название которых нужно прочитать из самого "
                            "файла, и нажмите ещё раз."))
            return
        download = self.reader.needs_download()
        if download:
            if not asked and self.settings["models_declined"]:  # "no" is remembered; the button asks again
                return
            answer = self.confirm(tr(
                "Для чтения файлов нужно один раз скачать модели распознавания (около 490 МБ). "
                "Ваши файлы никуда не отправляются. Скачать?"))
            self.settings["models_declined"] = not answer
            state.save_settings(self.settings)
            if not answer:
                return
        self._remember_ticks()
        known, results, found_count = self.known, [], [0]

        def job(progress):
            if download:
                self.reader.download(progress)
            for number, item in enumerate(chosen):
                progress(tr("Читаю: {name}", name=item.name), number, len(chosen))
                try:
                    duration = meta.video_info(item.path)["duration"] if item.kind == "video" else 0.0
                    found = content.read(item.path, duration, self.reader, known)
                    log.write(f"read file: {item.shown} | title: {found.title} | author: {found.author} | "
                              f"from: {found.source}\n{found.heard}")
                    results.append((item, found, ""))
                except Exception as error:  # one bad file does not stop the rest
                    log.error(f"reading {item.shown}")
                    results.append((item, None, str(error)))

        def show():  # each name appears as soon as its file is read, not only at the end
            if not results:
                return
            self._remember_ticks()
            while results:
                item, found, error = results.pop(0)
                self.ticked.discard(("r", id(item)))  # a new suggestion starts without a tick
                if found is None:
                    item.note, item.heard, item.seen = tr("не удалось прочитать файл"), error, True
                    continue
                content.keep(item, found)
                content.apply(item, found, self._taken(item))
                log.write(f"after reading: {item.shown} | new name: {item.proposed} | {item.note}")
                found_count[0] += bool(found.title)
            scan.name_copies(self.removals, self.items)
            self._refresh()

        def settle():  # what one file said also names the other days of its course
            before = {id(i): i.proposed for i in self.items}
            folders.unify(self.root, self.items)
            for item in self.items:
                if item.proposed != before[id(item)]:
                    self.ticked.discard(("r", id(item)))  # never a tick on a name nobody has seen
            self._refresh()

        def done(_):
            show()
            settle()
            self.say(tr("Названия найдены: {count} из {total}. Проверьте их и поставьте галочки.",
                        count=found_count[0], total=len(chosen)))
            self._report_failed_steps()

        def stopped():
            show()  # what was already read is not thrown away
            settle()
            self.say(tr("Остановлено. Ничего не изменено."), True)

        self._start(job, done, stopped, step=show)

    # ---------------- tables

    def live(self):
        return [i for i in self.items if not i.gone]

    def _show_again(self):
        self._remember_ticks()
        self._refresh()

    def _refresh(self):
        if not self.root:
            for table in (self.rename_table, self.copy_table, self.unclear_table, self.move_table,
                          self.lost_table, self.disk_table):
                table.empty = ""
                table.fill([])
            self.summary.setPlainText("")
            self._counts()
            return
        if self.pages.currentIndex() == 1:
            return
        for table, text in ((self.rename_table, tr("Переименовывать нечего.")),
                            (self.copy_table, tr("Копий не найдено.")), (self.move_table, tr("Раскладывать нечего.")),
                            (self.lost_table, tr("Файлов без автора нет."))):
            table.empty = text
        media = [i for i in self.live() if i.kind != "other"]
        shown = [i for i in media if i.broken or (i.new or not self.only_new.isChecked() or content.wants_reading(i))
                 and (i.proposed != i.name or not i.author or content.wants_reading(i))]
        shown.sort(key=lambda i: not i.broken)  # what cannot be opened is seen at once
        pending = [r for r in self.removals if r.pending]
        copies = {id(r.remove) for r in pending}
        targets = Counter((i.below, i.proposed.lower()) for i in shown if i.proposed != i.name and id(i) not in copies)
        lines = []
        for item in shown:
            note, tone = item.note, "warn" if not item.author or item.guess else ""
            changes = item.proposed != item.name
            copy = id(item) in copies
            if item.broken:
                note, tone = f"{item.broken}; {note}" if note else item.broken, "warn"
            if changes and (targets[item.below, item.proposed.lower()] > 1
                              or actions.taken(item.path, item.path.with_name(item.proposed))):
                note, tone = tr("имя занято, будет пропущен"), "warn"
            if copy:  # it still gets its name: what to do with the copy is decided later
                note, tone = f"{note}; {tr('это копия, см. вкладку «Копии»')}" if note else \
                    tr("это копия, см. вкладку «Копии»"), "warn"
            ticked = ("r", id(item)) in self.ticked  # also with the same name: ticked to be read
            offered = "" if item.unclear and not changes else item.proposed  # not the same name again
            lines.append((item, [item.shown, offered, note], ticked, tone))
        self.rename_table.fill(lines, lambda i: i.proposed != i.name)
        for line, item in enumerate(shown):
            if item.heard:  # what was read from the video, to name it by hand if the guess is wrong
                self.rename_table.hint(line, item.heard)

        self.copy_table.fill([(r, self._copy_cells(r, r.reason), ("d", id(r.remove)) in self.ticked,
                               "warn" if r.places else "") for r in pending],
                             lambda r: not r.places)  # "select all" leaves the ones that differ to a look
        differing = any(r.places for r in pending)
        self.copy_table.setColumnHidden(self.copy_table.columnCount() - 1, not differing)
        self.differ_button.setVisible(differing)
        self._can_differ()
        self.unclear_table.fill([(None, [a.shown, b.shown, why], False, "warn")
                                 for a, b, why in self.unclear if not a.gone and not b.gone])

        lines = []
        # a file inside a folder never leaves it: only the files of one course get a folder there
        for move in folders.plan(self.root, self.items, self.settings["exclusions"], self.settings["keep_in_root"],
                                 self.known):
            copy = move.item is not None and id(move.item) in copies
            what = move.item.shown if move.item else tr("[папка курса] {name}", name=move.source.name)
            guess = move.item is not None and move.item.guess
            waits = move.item is not None and move.item.proposed != move.item.name
            note = tr("это копия, сначала вкладка «Копии»") if copy else \
                tr("сначала вкладка «Переименование»") if waits else \
                tr("автор угадан по тексту, проверьте") if guess else \
                tr("одна серия, новая папка") if move.series and move.new_folder else \
                tr("одна серия") if move.series else \
                tr("новая папка") if move.new_folder else ""
            key = self._move_key(move)
            ticked = not copy and key in self.ticked
            lines.append((move, [what, move.folder, note], ticked, "warn" if copy or waits or guess else ""))
        self.move_table.fill(lines, lambda m: m.item is None or id(m.item) not in copies)

        kept = [names.norm(p) for p in self.settings["keep_in_root"] if names.norm(p)]
        lost = [i for i in media if not i.below and not i.author and not any(p in names.norm(i.name) for p in kept)]
        self.lost_table.fill([(i, [i.name, tr("видео") if i.kind == "video" else "PDF"],
                               id(i) not in copies and ("n", id(i)) in self.ticked, "") for i in lost],
                             lambda i: id(i) not in copies)
        self._summary()
        self._counts()

    def _copy_cells(self, removal, why):
        keep = removal.keep
        where = f"{keep.path.parent.name}{os.sep}{keep.name}" if keep.moved else keep.shown
        stays = f"{where}  ({size_text(keep.size)})"
        if removal.takes:
            stays += "  " + tr("→ получит имя и место: {path}", path=os.path.relpath(removal.takes, self.root))
        return [f"{removal.remove.shown}  ({size_text(removal.remove.size)})", stays, why,
                dupes.differs(removal)]

    # ---------------- where two copies differ

    def _current_copy(self):
        line = self.copy_table.currentRow()
        pending = self.copy_table._keys
        return pending[line] if 0 <= line < len(pending) else None

    def _can_differ(self):
        removal = self._current_copy()
        self.differ_button.setEnabled(bool(removal and removal.places))

    def show_differences(self, removal=None, parent=None):
        removal = removal or self._current_copy()
        if removal and removal.places:
            DifferDialog(removal, self.open_at, parent or self).exec()

    def open_at(self, removal, place, side):
        """Opens a piece of one of the two files where they differ; the file itself is only read."""
        item = removal.remove if side == "goes" else removal.keep
        _, low, high, there = place
        start, end = (low, high) if side == "goes" else (there, there + high - low)
        try:
            piece = clips.cut(item.path, start, end, tr("уходящий") if side == "goes" else tr("остающийся"))
        except Exception:
            log.error(f"a piece of {item.shown} at {start}")
            self.say(tr("Не получилось вырезать кусок. Откройте файл сами: {name}, минута {time}.",
                        name=item.shown, time=compare.clock(start)), True)
            return
        log.write(f"opened: {item.shown} at {compare.clock(start)} | {piece}")
        self.opener(piece)

    def _review(self, removals):
        rows = [(r, self._copy_cells(r, r.how), "warn" if r.places else "") for r in removals]
        for _, cells, _ in rows:
            cells[3] = cells[3] or tr("ничего")
        dialog = ReviewDialog(rows, self.show_differences, self)
        return dialog.chosen() if dialog.exec() else []

    def _remember_ticks(self):
        """So that the ticks the person made stay after the tables are redrawn."""
        for table, key_of in ((self.rename_table, lambda i: ("r", id(i))),
                              (self.copy_table, lambda r: ("d", id(r.remove))),
                              (self.move_table, self._move_key),
                              (self.lost_table, lambda i: ("n", id(i)))):
            for row_key, ticked in table.changes():
                (self.ticked.add if ticked else self.ticked.discard)(key_of(row_key))

    @staticmethod
    def _move_key(move):
        """A file keeps its key when it gets a new name; a course folder is known by its path."""
        return ("m", id(move.item) if move.item else str(move.source))

    def _counts(self):
        # never greyed out over a list of files: pressing it says what to do when there is nothing to read
        self.read_button.setEnabled(bool(self.root) and any(i.kind != "other" for i in self.live()))
        ticked = any(i.kind in ("video", "pdf") for i in self.rename_table.checked())
        number = len(self.to_read())
        if (self.read_button.objectName() == "primary") != ticked:  # it lights up for the ticked files
            self.read_button.setObjectName("primary" if ticked else "")
            self.read_button.style().unpolish(self.read_button)
            self.read_button.style().polish(self.read_button)
        self.read_button.setText(tr("Прочитать названия из файлов") + (f" ({number})" if number else ""))
        for table, control, text in ((self.rename_table, self.rename_button, tr("Подтвердить переименование")),
                                     (self.copy_table, self.delete_button, tr("Подтвердить удаление")),
                                     (self.move_table, self.move_button, tr("Подтвердить раскладку")),
                                     (self.disk_table, self.copy_button, tr("Подтвердить копирование"))):
            number = len(table.checked())
            if table is self.rename_table:  # a name that stays the same is not renamed
                number = sum(1 for i in table.checked() if i.proposed != i.name)
            control.setText(f"{text} ({number})")
            control.setEnabled(number > 0)
        kinds = [i.kind for i in self.lost_table.checked()]
        for control, kind, text in ((self.lost_video, "video", tr("Видео → «Под вопросом»")),
                                    (self.lost_pdf, "pdf", tr("PDF → «Книги для сортировки»"))):
            control.setText(f"{text} ({kinds.count(kind)})")
            control.setEnabled(kind in kinds)

    def edit_name(self, item, text):
        text = names.INVISIBLE.sub("", text)  # direction marks are never part of a file name
        self._remember_ticks()
        suffix = item.path.suffix
        stem = text[:-len(suffix)] if suffix and text.lower().endswith(suffix.lower()) else text
        if item.kind != "other" and names.sanitize(stem):
            new = names.sanitize(stem) + suffix.lower()
            item.proposed = item.name if new == item.name else new
            author = names.parse_final(item.proposed, item.kind, self.known)
            item.author = author if author and names.plausible_typed(author) else ""
            item.guess = item.unclear = False
            item.cache["typed"] = True
            item.note = tr("исправлено вами") if item.author else tr("автор не найден")
            self.ticked.add(("r", id(item)))  # a name the person typed is their choice of this row
        # redraw after the editor has closed
        QTimer.singleShot(0, self._refresh)

    # ---------------- the confirm buttons

    def _after_action(self, text):
        try:
            state.remember(self.root, self.items)
        except OSError as error:  # a full disk: the tables must still show what really happened
            text += " " + tr("Ошибка: {text}", text=str(error))
        self._refresh()
        skipped = len(self.journal.skipped())
        if skipped:
            text += tr(" Пропущено всего: {skipped}, причины на вкладке «Итог».", skipped=skipped)
        if self.journal.error:
            text += " " + tr("Журнал не удалось записать: {error}", error=self.journal.error)
        self.say(text, bool(skipped or self.journal.error))

    def do_rename(self):
        chosen = self.rename_table.checked()
        self._remember_ticks()
        done = 0
        for item in chosen:
            if item.proposed != item.name and actions.rename(item, item.proposed, self.journal):
                self.ticked.discard(("r", id(item)))
                done += 1
        self._after_action(tr("Переименовано: {done}.", done=done))

    def do_delete(self):
        chosen = self.copy_table.checked()
        self._remember_ticks()
        if not chosen:
            return
        listed = len(chosen)
        chosen = self.review(chosen)
        log.write("reviewed before deleting: " + f"{len(chosen)} of {listed}\n"
                  + "\n".join(f"to the Recycle Bin: {r.remove.shown} | stays: {r.keep.shown} | {r.how} | "
                              f"{dupes.differs(r)}" for r in chosen))
        if not chosen:
            self.say(tr("Ничего не удалено."))
            return

        def job(progress):  # exact copies are read once more: in the background, it takes a while
            proven = {}
            for number, removal in enumerate(chosen):
                if removal.exact:
                    progress(tr("Сравниваю: {name}", name=removal.remove.name), number, len(chosen))
                    proven[id(removal)] = actions.same_bytes(removal)
                cancel.check()
            return proven

        def done(proven):
            count = 0
            self.acting = True  # one file at a time, so that "Stop" works between them
            self._lock(True)
            self.stop_button.setEnabled(not self.stop_requested)
            self.stop_button.show()
            try:
                for removal in chosen:
                    QApplication.processEvents()
                    if self.stop_requested:
                        break
                    if actions.remove(removal, self.journal, self.trash, proven.get(id(removal))):
                        count += 1
                        actions.take_place(removal, self.root, self.journal)
            finally:
                self.acting = False
                self.stop_button.hide()
                self._lock(False)
                cancel.clear()
            self._after_action(tr("Удалено в Корзину: {done}.", done=count))
            if self.stop_requested:
                self.say(tr("Остановлено. Удалено в Корзину: {done}.", done=count), True)

        self._start(job, done)

    def do_move(self):
        chosen = self.move_table.checked()
        self._remember_ticks()
        # files first: a course folder moving must not change where a file is
        done = sum(actions.move(m, self.root, self.journal)
                   for m in sorted(chosen, key=lambda m: m.item is None))
        self._after_action(tr("Перемещено: {done}.", done=done))

    def do_no_author(self, kind):
        chosen = [i for i in self.lost_table.checked() if i.kind == kind]
        self._remember_ticks()
        planned = folders.plan_no_author(self.root, chosen, kind, self.settings["keep_in_root"])
        done = sum(actions.move(m, self.root, self.journal) for m in planned)
        self._after_action(tr("Перемещено: {done}.", done=done))

    def do_copy(self):
        chosen = [t for t in self.disk_table.checked() if t.status == "copy"]
        if not chosen:
            self.say(tr("Отмечены только файлы, которые копировать нельзя."), True)
            return
        source, disk, journal = self.root, self.disk_root, self.journal
        total = sum(t.size for t in chosen)
        try:
            free = onkey.free_space(disk)
        except OSError:  # unplugged since the scan
            self.say(tr("Диск не найден. Подключите его и выберите заново."), True)
            return
        if total > free:
            self.say(tr("На диске не хватает места. Снимите часть галочек."), True)
            return
        before = len(journal.skipped())

        def job(progress):
            copied, done_bytes, shown = 0, 0, -1
            for task in chosen:
                text = tr("Копирую: {name}", name=task.relative)

                def written(count, text=text):
                    nonlocal done_bytes, shown
                    done_bytes += count
                    part = min(1000, done_bytes * 1000 // max(total, 1))  # the bar moves by bytes
                    if part != shown:
                        shown = part
                        progress(text, part, 1000)

                progress(text, max(shown, 0), 1000)
                copied += onkey.copy_one(source, disk, task, journal, written)
            return copied

        def done(copied):
            self.disk_table.empty = ""
            self.disk_table.fill([])
            text = tr("Скопировано: {copied} из {total}. Пропущено: {skipped}. Журнал: {path}",
                      copied=copied, total=len(chosen), skipped=len(chosen) - copied, path=str(journal.path))
            failures = journal.skipped()[before:]
            if failures:
                text += "\n" + "\n".join(f"{i18n.isolate(was)}: {reason}" for _, was, _, _, reason in failures[:8])
                self.say(tr("Скопировано не всё. Причины показаны выше."), True)
            else:
                self.say(tr("Готово. Чтобы проверить, нажмите «Сканировать» ещё раз."))
            self.disk_info.setText(text)

        def stopped():
            self.disk_table.empty = ""
            self.disk_table.fill([])
            self.say(tr("Остановлено. Уже скопированные файлы остались на диске."), True)

        self._start(job, done, stopped)

    # ---------------- result

    def _summary(self):
        journal = self.journal
        lines = [tr("Переименовано: {count}", count=journal.count("переименование")),
                 tr("Перемещено файлов: {count}", count=journal.count("перемещение")),
                 tr("Перемещено папок курсов: {count}", count=journal.count("перемещение папки курса")),
                 tr("Удалено в Корзину: {count}", count=journal.count("удаление копии"))]
        lost = [i.name for i in self.live() if i.kind != "other" and not i.below and not i.author]
        def listed(values):
            return [f"  {i18n.isolate(value)}" for value in values]

        lines += ["", tr("Без автора: {count}", count=len(lost))] + listed(lost)
        moved_lost = [w for a, w, n, ok, _ in journal.results
                      if ok and a == "перемещение" and n.split(os.sep)[0] in (scan.NO_AUTHOR_VIDEO, scan.NO_AUTHOR_PDF)]
        if moved_lost:
            lines += ["", tr("Без автора, перенесены в отдельные папки: {count}", count=len(moved_lost))] + listed(moved_lost)
        skipped = journal.skipped()
        if skipped:
            lines += ["", tr("Пропущено: {count}", count=len(skipped))] + [f"  {i18n.isolate(was)}: {reason}" for _, was, _, _, reason in skipped]
        unclear = [(a, b, why) for a, b, why in self.unclear if not a.gone and not b.gone]
        if unclear:
            lines += ["", tr("Неясные копии, оставлены оба файла: {count}", count=len(unclear))]
            lines += [tr("  {a}  и  {b}: {why}", a=a.name, b=b.name, why=why) for a, b, why in unclear]
        read = [i for i in self.live() if i.heard]
        if read:
            lines += ["", tr("Прочитано из видео:")]
            for item in read:
                lines += [f"  {i18n.isolate(item.shown)}"] + [f"    {text}" for text in item.heard.split("\n")]
        lines += ["", tr("Не тронуто по правилам и исключениям: {count}", count=len(self.skipped))]
        lines += listed(self.skipped)
        lines += ["", tr("Журнал: {path}", path=journal.path if journal.results else tr("появится после первого действия"))]
        if journal.error:
            lines.append(tr("Журнал не удалось записать: {error}", error=journal.error))
        self.summary.setPlainText("\n".join(lines))

    def open_journal(self):
        """Everything this run did, errors with their place included."""
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(log.path())))
