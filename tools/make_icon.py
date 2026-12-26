"""Draws assets/app.ico, the icon of the .exe, the installer and the shortcuts: a green tile with the letter D and a tick.

    python tools/make_icon.py
"""
import os
import struct
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "windows" if os.name == "nt" else "offscreen")

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (QColor, QFont, QGuiApplication, QImage, QLinearGradient, QPainter,  # noqa: E402
                           QPainterPath, QPen)

ROOT = Path(__file__).resolve().parent.parent
SIZES = (16, 24, 32, 48, 64, 128, 256)


def picture(size: int) -> bytes:
    image = QImage(size, size, QImage.Format_ARGB32)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(size / 256, size / 256)
    painter.setPen(Qt.NoPen)

    tile = QLinearGradient(QPointF(14, 40), QPointF(242, 226))
    tile.setColorAt(0, QColor("#0f766e"))
    tile.setColorAt(1, QColor("#22c55e"))
    painter.setBrush(tile)
    painter.drawRoundedRect(QRectF(14, 14, 228, 228), 56, 56)

    font = QFont("Segoe UI")
    font.setPixelSize(168)
    font.setBold(True)
    letter = QPainterPath()
    letter.addText(0, 0, font, "D")
    box = letter.boundingRect()
    letter.translate(112 - box.center().x(), 118 - box.center().y())
    painter.fillPath(letter, QColor("white"))

    painter.setBrush(QColor("white"))  # the "done" tick in a circle
    painter.drawEllipse(QRectF(140, 140, 92, 92))
    painter.setPen(QPen(QColor("#15803d"), 16, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.drawPolyline([QPointF(163, 188), QPointF(180, 204), QPointF(210, 170)])
    painter.end()

    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(data)


def main():
    app = QGuiApplication.instance() or QGuiApplication([])  # fonts need it
    pictures = [(size, picture(size)) for size in SIZES]
    header = struct.pack("<HHH", 0, 1, len(pictures))
    offset = len(header) + 16 * len(pictures)
    entries, body = b"", b""
    for size, data in pictures:
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset + len(body))
        body += data
    (ROOT / "assets" / "app.ico").write_bytes(header + entries + body)
    (ROOT / "build").mkdir(exist_ok=True)
    (ROOT / "build" / "app-icon-preview.png").write_bytes(pictures[-1][1])
    del app


if __name__ == "__main__":
    main()
