"""The language list at the top of the windows, and right-to-left for Hebrew."""
from PySide6.QtCore import QLibraryInfo, QTranslator, Qt
from PySide6.QtWidgets import QApplication, QComboBox

from core import i18n

MARK = "\u200e"  # invisible "this is left to right" mark


def apply_language(code: str):
    i18n.set_language(code)
    app = QApplication.instance()
    for old in app.findChildren(QTranslator):  # Qt's own dialogs ("Yes", "Cancel", folder picker)
        app.removeTranslator(old)
        old.setParent(None)
    translator = QTranslator(app)
    if code != "en" and translator.load(f"qtbase_{code}",
                                        QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(translator)
    app.setLayoutDirection(
        Qt.LayoutDirection.RightToLeft if i18n.is_rtl() else Qt.LayoutDirection.LeftToRight)


def language_box(chosen) -> QComboBox:
    """chosen(code) is called when the person picks another language."""
    box = QComboBox()
    for code, name in i18n.LANGUAGES:
        box.addItem(name, code)
    box.setCurrentIndex(box.findData(i18n.language()))
    box.activated.connect(lambda index: chosen(box.itemData(index)))
    return box


def shown(text: str) -> str:
    """In a right-to-left table a name without Hebrew letters keeps its own order."""
    if i18n.is_rtl() and text and not any("\u0590" <= char <= "\u05ff" for char in text):
        return MARK + text + MARK
    return text
