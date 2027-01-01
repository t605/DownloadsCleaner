"""The Dark SaaS Glass look."""
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPalette, QRadialGradient
from PySide6.QtWidgets import QApplication, QDialog, QWidget

TOP, BOTTOM, DIALOG = "#0a0d1f", "#131a36", "#111632"
TEXT, MUTED = "#eef0ff", "#a6abd1"
WARN, GOOD = "#fbbf24", "#34d399"
GLOWS = ((0.88, 0.0, 0.55, "#8b5cf6", 110), (0.05, 1.0, 0.6, "#06b6d4", 80), (0.45, 0.55, 0.5, "#4f46e5", 45))
ACCENT = "qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #8b5cf6, stop:1 #22b8d6)"
ACCENT_HOVER = "qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #9d75fa, stop:1 #38cbe8)"
EDGE = "rgba(255,255,255,0.18)"
CONTROL = "rgba(255,255,255,0.08)"

STYLE = f"""
QWidget {{ color: {TEXT}; font-size: 14px; }}
QDialog, QMessageBox {{ background: {DIALOG}; }}
QLabel, QCheckBox {{ background: transparent; }}
QLabel#title {{ font-size: 24px; font-weight: 700; }}
QLabel#muted {{ color: {MUTED}; }}
QFrame#card {{ background: rgba(255,255,255,0.055); border: 1px solid rgba(255,255,255,0.13); border-radius: 22px; }}
QPushButton {{ background: {CONTROL}; border: 1px solid {EDGE}; border-radius: 16px; padding: 8px 18px; min-height: 20px; }}
QPushButton:hover {{ background: rgba(255,255,255,0.16); }}
QPushButton:disabled {{ color: {MUTED}; background: transparent; }}
QPushButton#primary {{ background: {ACCENT}; border: 1px solid transparent; color: white; font-weight: 700; padding: 9px 24px; }}
QPushButton#primary:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#primary:disabled {{ background: {CONTROL}; color: {MUTED}; }}
QPushButton#mode:checked {{ background: {ACCENT}; border: 1px solid transparent; color: white; font-weight: 700; }}
QLineEdit, QPlainTextEdit {{ background: {CONTROL}; border: 1px solid {EDGE}; border-radius: 14px; padding: 7px 14px;
    selection-background-color: #6d4fd6; }}
QTableWidget {{ background: transparent; border: none; gridline-color: transparent; outline: 0;
    alternate-background-color: rgba(255,255,255,0.035); selection-background-color: rgba(139,92,246,0.28); }}
QTableWidget::item {{ padding: 4px 8px; }}
QTableWidget QLineEdit {{ border-radius: 4px; padding: 0 4px; background: {DIALOG}; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: transparent; color: {MUTED}; border: none; border-bottom: 1px solid {EDGE};
    padding: 6px 8px; font-weight: 600; }}
QTableCornerButton::section {{ background: transparent; border: none; }}
QTableView::indicator, QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 5px;
    border: 1px solid rgba(255,255,255,0.55); background: {CONTROL}; }}
QTableView::indicator:checked, QCheckBox::indicator:checked {{ background: {ACCENT}; border: 1px solid white; }}
QCheckBox::indicator:indeterminate {{ background: rgba(139,92,246,0.55); border: 1px solid white; }}
QTabWidget::pane {{ border: none; }}
QTabBar {{ background: transparent; }}
QTabBar::tab {{ background: {CONTROL}; border: 1px solid rgba(255,255,255,0.13); border-radius: 16px; padding: 7px 18px;
    min-height: 20px; margin: 2px 4px; color: {MUTED}; }}
QTabBar::tab:selected {{ background: {ACCENT}; color: white; font-weight: 700; }}
QPushButton:focus, QPushButton#primary:focus, QPushButton#mode:checked:focus {{ border: 2px solid #67e8f9; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border: 2px solid #67e8f9; }}
QCheckBox::indicator:focus {{ border: 2px solid #67e8f9; }}
QTabBar::tab:focus {{ border: 2px solid #67e8f9; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle {{ background: {EDGE}; border-radius: 5px; min-height: 40px; min-width: 40px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; height: 0; width: 0; }}
QComboBox {{ background: {CONTROL}; border: 1px solid {EDGE}; border-radius: 16px; padding: 8px 14px; min-height: 20px; }}
QComboBox QAbstractItemView {{ background: {DIALOG}; border: 1px solid {EDGE}; selection-background-color: #6d4fd6; }}
QProgressBar {{ background: {CONTROL}; border: none; border-radius: 3px; max-height: 6px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
QToolTip {{ background: {DIALOG}; color: {TEXT}; border: 1px solid {EDGE}; }}
"""


def apply(app: QApplication):
    app.setStyle("Fusion")
    palette = QPalette()
    for role, colour in ((QPalette.ColorRole.Window, DIALOG), (QPalette.ColorRole.Base, DIALOG),
                         (QPalette.ColorRole.AlternateBase, TOP), (QPalette.ColorRole.Button, DIALOG),
                         (QPalette.ColorRole.Text, TEXT), (QPalette.ColorRole.WindowText, TEXT),
                         (QPalette.ColorRole.ButtonText, TEXT), (QPalette.ColorRole.PlaceholderText, MUTED)):
        palette.setColor(role, QColor(colour))
    app.setPalette(palette)
    app.setStyleSheet(STYLE)


def paint_backdrop(widget: QWidget):
    painter = QPainter(widget)
    gradient = QLinearGradient(0, 0, 0, widget.height())
    gradient.setColorAt(0, QColor(TOP))
    gradient.setColorAt(1, QColor(BOTTOM))
    painter.fillRect(widget.rect(), gradient)
    for x, y, radius, colour, alpha in GLOWS:
        glow = QRadialGradient(x * widget.width(), y * widget.height(), radius * widget.width())
        inner, outer = QColor(colour), QColor(colour)
        inner.setAlpha(alpha)
        outer.setAlpha(0)
        glow.setColorAt(0, inner)
        glow.setColorAt(1, outer)
        painter.fillRect(widget.rect(), glow)


class Backdrop(QWidget):
    def paintEvent(self, event):
        paint_backdrop(self)


class GlassDialog(QDialog):
    def paintEvent(self, event):
        paint_backdrop(self)
