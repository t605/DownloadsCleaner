"""Очистка загрузок. Run: DownloadsCleaner.bat (from source) or DownloadsCleaner.exe."""
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

from core import install, paths


def report(text: str):
    """The last resort, when our own window cannot open: a message box of the system."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, "Downloads Cleaner", 0x10)
    elif shutil.which("zenity"):
        subprocess.run(["zenity", "--error", "--no-wrap", "--no-markup", "--text", text], check=False)


def watch_errors():
    """A mistake inside a button must be seen, not vanish: the program has no console."""
    from PySide6.QtWidgets import QApplication, QMessageBox

    from core import log
    from core.i18n import tr
    busy = []

    def unexpected(kind, value, trace):
        path = paths.log_error("".join(traceback.format_exception(kind, value, trace)))
        if not busy:  # one box at a time
            busy.append(True)
            QMessageBox.warning(QApplication.activeWindow(), "Downloads Cleaner", tr(
                "Непредвиденная ошибка: {text}. Подробности: {path}",
                text=f"{kind.__name__}: {value}", path=str(path)))
            busy.clear()

    sys.excepthook = unexpected
    log.watch_crashes()


def run_gui() -> int:
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from ui import theme
    from ui.main_window import MainWindow

    if sys.platform == "win32":  # our own taskbar icon instead of Python's
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("michael.downloadscleaner")
    app = QApplication(sys.argv)
    icon = paths.asset("app.ico")  # taskbar and title bar: the same as the desktop shortcut
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    app.setDesktopFileName("downloadscleaner")
    theme.apply(app)
    watch_errors()
    windows = []

    def open_window():
        window = MainWindow(auto=True)
        if windows:  # the language was changed: same place, new texts
            old = windows.pop()
            window.setGeometry(old.geometry())
            window.show()
            old.close()
            old.deleteLater()
        else:
            window.show()
            QTimer.singleShot(0, window.scan_on_open)
        windows.append(window)
        window.language_changed.connect(open_window, Qt.ConnectionType.QueuedConnection)

    open_window()
    return app.exec()


def run_setup(uninstall: bool) -> int:
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from ui import theme
    from ui.setup_window import SetupWindow

    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(paths.asset("app.ico"))))
    theme.apply(app)
    window = SetupWindow(uninstall)
    window.show()
    result = app.exec()
    window.finish()
    return result


def main() -> int:
    try:
        if "--selftest" in sys.argv:
            from core import selftest
            selftest.run()
            return 0
        if sys.platform == "win32" and getattr(sys, "frozen", False):
            if "--quiet" in sys.argv:  # no window: used by the automatic checks
                if "--uninstall" in sys.argv:
                    install.uninstall()
                    return 0
                if "--install" in sys.argv:
                    install.install(Path(sys.executable))
                    return 0
            if "--uninstall" in sys.argv:
                return run_setup(True)
            if install.is_setup(sys.executable):  # DownloadsCleaner-Setup.exe installs itself
                return run_setup(False)
        return run_gui()
    except Exception:
        if "--selftest" in sys.argv:
            path = paths.data_dir() / "selftest.txt"
            path.write_text(traceback.format_exc(), encoding="utf-8")
        else:
            path = paths.log_error()
        if "--selftest" not in sys.argv and "--quiet" not in sys.argv:
            report(f"Downloads Cleaner could not start.\nDetails: {path}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
