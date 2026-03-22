# ui/utils.py
from PyQt6.QtGui import QPixmap, QColor, QPainter, QLinearGradient, QFont
from PyQt6.QtCore import Qt, QRect


def placeholder_cover(size: int) -> QPixmap:
    pix = QPixmap(size, size)
    pix.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    grad = QLinearGradient(0, 0, 0, size)
    grad.setColorAt(0, QColor("#2a2a3a"))
    grad.setColorAt(1, QColor("#1a1a28"))
    painter.setBrush(grad)
    painter.setPen(QColor("#444"))
    painter.drawRoundedRect(QRect(0, 0, size, size), 8, 8)
    painter.setPen(QColor("#666"))
    font = QFont()
    font.setPointSize(size // 4)
    painter.setFont(font)
    painter.drawText(QRect(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, "🎧")
    painter.end()
    return pix