"""Очистка загрузок. Run: DownloadsCleaner.bat (from source) or DownloadsCleaner.exe."""
import sys
import traceback

from core import install, paths


def run_gui() -> int:
    from PySide6.QtCore import Qt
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
    windows = []

    def open_window():
        window = MainWindow()
        if windows:  # the language was changed: same place, new texts
            old = windows.pop()
            window.setGeometry(old.geometry())
            window.show()
            old.close()
            old.deleteLater()
        else:
            window.show()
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
    return app.exec()


def main() -> int:
    try:
        if "--selftest" in sys.argv:
            from core import selftest
            selftest.run()
            return 0
        if sys.platform == "win32" and getattr(sys, "frozen", False):
            if "--uninstall" in sys.argv:
                return run_setup(True)
            if install.is_setup(sys.executable):  # DownloadsCleaner-Setup.exe installs itself
                return run_setup(False)
        return run_gui()
    except Exception:
        name = "selftest.txt" if "--selftest" in sys.argv else "log.txt"
        (paths.data_dir() / name).write_text(traceback.format_exc(), encoding="utf-8")
        return 1


if __name__ == "__main__":
    sys.exit(main())
