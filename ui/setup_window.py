"""The small window of DownloadsCleaner-Setup.exe and of removing the program."""
import subprocess
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from core import install, paths

from .theme import GlassDialog


class SetupWindow(GlassDialog):
    def __init__(self, uninstall=False):
        super().__init__()
        self.uninstall, self.installed = uninstall, None
        self.setWindowTitle("Очистка загрузок: " + ("удаление" if uninstall else "установка"))
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(14)
        header = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(QIcon(str(paths.asset("app.ico"))).pixmap(56, 56))
        title = QLabel("Очистка загрузок")
        title.setObjectName("title")
        header.addWidget(logo)
        header.addWidget(title)
        header.addStretch(1)
        layout.addLayout(header)
        self.text = QLabel("Удалить программу с этого компьютера? Настройки и журналы останутся." if uninstall else
                           "Программа установится только для вас, без прав администратора. "
                           "Появятся значки на рабочем столе и в меню «Пуск».")
        self.text.setWordWrap(True)
        layout.addWidget(self.text)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.cancel = QPushButton("Отмена")
        self.cancel.clicked.connect(self.close)
        self.go = QPushButton("Удалить" if uninstall else "Установить")
        self.go.setObjectName("primary")
        self.go.clicked.connect(self.act)
        buttons.addWidget(self.cancel)
        buttons.addWidget(self.go)
        layout.addLayout(buttons)

    def act(self):
        if self.installed:  # the button now says "Запустить"
            subprocess.Popen([str(self.installed)], cwd=str(self.installed.parent))
            self.close()
            return
        try:
            if self.uninstall:
                install.uninstall()
                self.text.setText("Программа удалена.")
                self.go.hide()
            else:
                self.installed = install.install(Path(sys.executable))
                self.text.setText("Готово. Значок «DownloadsCleaner» есть на рабочем столе и в меню «Пуск».")
                self.go.setText("Запустить")
            self.cancel.setText("Закрыть")
        except PermissionError:
            self.text.setText("Не получилось: закройте программу «Очистка загрузок» и попробуйте ещё раз.")
        except (OSError, subprocess.SubprocessError) as error:
            self.text.setText(f"Не получилось: {error}")
