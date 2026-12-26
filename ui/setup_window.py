"""The small window of DownloadsCleaner-Setup.exe and of removing the program."""
import subprocess
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from core import install, paths, state
from core.i18n import tr

from .language import apply_language, language_box
from .theme import GlassDialog


class SetupWindow(GlassDialog):
    def __init__(self, uninstall=False):
        super().__init__()
        self.uninstall, self.installed, self.removed, self.problem = uninstall, None, False, None
        self.leftover = None  # the program file, deleted once this window is closed
        self.settings = state.load_settings(keep=True)
        apply_language(self.settings["language"])
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(14)
        header = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(QIcon(str(paths.asset("app.ico"))).pixmap(56, 56))
        self.title = QLabel()
        self.title.setObjectName("title")
        header.addWidget(logo)
        header.addWidget(self.title)
        header.addStretch(1)
        self.language = language_box(self.choose_language)
        header.addWidget(self.language)
        layout.addLayout(header)
        self.text = QLabel()
        self.text.setWordWrap(True)
        layout.addWidget(self.text)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.cancel = QPushButton()
        self.cancel.clicked.connect(self.close)
        self.go = QPushButton()
        self.go.setObjectName("primary")
        self.go.clicked.connect(self.act)
        buttons.addWidget(self.cancel)
        buttons.addWidget(self.go)
        layout.addLayout(buttons)
        self.retranslate()

    def choose_language(self, code):
        """Also remembered: the program then opens in the language picked here."""
        apply_language(code)
        self.settings["language"] = code
        state.save_settings(self.settings)
        self.retranslate()

    def retranslate(self):
        self.setWindowTitle(tr("Очистка загрузок: удаление") if self.uninstall else tr("Очистка загрузок: установка"))
        self.title.setText(tr("Очистка загрузок"))
        done = bool(self.installed) or self.removed
        if self.problem:
            text = self.problem()
        elif self.removed:
            text = tr("Программа удалена.")
        elif self.installed:
            text = tr("Готово. Значок «DownloadsCleaner» есть на рабочем столе и в меню «Пуск».")
        elif self.uninstall:
            text = tr("Удалить программу с этого компьютера? Настройки и журналы останутся.")
        else:
            text = tr("Программа установится только для вас, без прав администратора. "
                      "Появятся значки на рабочем столе и в меню «Пуск».")
        self.text.setText(text)
        self.cancel.setText(tr("Закрыть") if done else tr("Отмена"))
        self.go.setText(tr("Запустить") if self.installed else tr("Удалить") if self.uninstall else tr("Установить"))
        self.go.setVisible(not self.removed)

    def _delete_on_close(self, exe):
        self.leftover = exe

    def finish(self):
        """Called after the window is gone: only then can the running program be deleted."""
        if self.leftover:
            install.delete_later(self.leftover)
            self.leftover = None

    def act(self):
        if self.installed:  # the button now says "Start"
            subprocess.Popen([str(self.installed)], cwd=str(self.installed.parent))
            self.close()
            return
        self.problem = None
        try:
            if self.uninstall:
                install.uninstall(delete=self._delete_on_close)
                self.removed = True
            else:
                self.installed = install.install(Path(sys.executable))
        except PermissionError:
            self.problem = lambda: tr("Не получилось: закройте программу «Очистка загрузок» и попробуйте ещё раз.")
        except (OSError, subprocess.SubprocessError) as error:
            message = str(error)
            self.problem = lambda: tr("Не получилось: {error}", error=message)
        self.retranslate()
