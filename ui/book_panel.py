"""
ui/book_panel.py — Detail panel shown on the right when a book is selected.
Displays metadata, cover art, and allows category assignment.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QPushButton, QCheckBox, QFrame, QInputDialog
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPixmap, QFont, QColor

import db


class BookPanel(QWidget):
    categories_changed = pyqtSignal()
    title_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(220)
        self.setMaximumWidth(300)
        self._book_id = None
        self._folder_path = None
        self._setup_ui()
        self.clear()

    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(scroll)

        container = QWidget()
        scroll.setWidget(container)

        layout = QVBoxLayout(container)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        # Cover art
        self.cover_label = QLabel()
        self.cover_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover_label.setFixedHeight(200)
        self.cover_label.setStyleSheet("background: #2a2a2a; border-radius: 8px;")
        layout.addWidget(self.cover_label)

        # Title row with edit button
        title_row = QHBoxLayout()
        self.title_label = QLabel()
        self.title_label.setWordWrap(True)
        self.title_label.setFont(QFont("", 14, QFont.Weight.Bold))
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_row.addWidget(self.title_label)
        edit_btn = QPushButton("✎")
        edit_btn.setFixedSize(24, 24)
        edit_btn.setFlat(True)
        edit_btn.setToolTip("Edit title")
        edit_btn.clicked.connect(self._edit_title)
        title_row.addWidget(edit_btn, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addLayout(title_row)

        # Author
        self.author_label = QLabel()
        self.author_label.setWordWrap(True)
        self.author_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.author_label.setStyleSheet("color: #aaa;")
        layout.addWidget(self.author_label)

        # Narrator
        self.narrator_label = QLabel()
        self.narrator_label.setWordWrap(True)
        self.narrator_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.narrator_label.setStyleSheet("color: #888; font-style: italic;")
        layout.addWidget(self.narrator_label)

        # Duration
        self.duration_label = QLabel()
        self.duration_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.duration_label.setStyleSheet("color: #777; font-size: 12px;")
        layout.addWidget(self.duration_label)

        # Divider
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: #333;")
        layout.addWidget(line)

        # Categories section
        cat_header = QLabel("Categories")
        cat_header.setFont(QFont("SF Pro Display", 11, QFont.Weight.Bold))
        layout.addWidget(cat_header)

        self.cat_container = QVBoxLayout()
        self.cat_container.setSpacing(4)
        layout.addLayout(self.cat_container)

        layout.addStretch()

        # Divider
        line2 = QFrame()
        line2.setFrameShape(QFrame.Shape.HLine)
        line2.setStyleSheet("color: #333;")
        layout.addWidget(line2)

        # Location section
        loc_header = QLabel("Location")
        loc_header.setFont(QFont("", 11, QFont.Weight.Bold))
        layout.addWidget(loc_header)

        self.path_label = QLabel()
        self.path_label.setWordWrap(True)
        self.path_label.setStyleSheet("color: #888; font-size: 10px;")
        layout.addWidget(self.path_label)

        self.open_folder_btn = QPushButton("📂  Show in Finder")
        self.open_folder_btn.clicked.connect(self._open_in_finder)
        self.open_folder_btn.setVisible(False)
        layout.addWidget(self.open_folder_btn)

    # ── Public API ────────────────────────────────────────────────────────────

    def show_selection_count(self, count: int):
        self._book_id = None
        self._folder_path = None
        self.cover_label.setPixmap(QPixmap())
        self.cover_label.setText("")
        self.title_label.setText(f"{count} books selected")
        self.author_label.setText("Right-click to manage categories\nor remove from catalogue.")
        self.narrator_label.setText("")
        self.duration_label.setText("")
        self.path_label.setText("")
        self.open_folder_btn.setVisible(False)
        self._clear_categories()

    def show_book(self, book_row):
        self._book_id = book_row["id"]
        self._populate(book_row)

    def clear(self):
        self._book_id = None
        self._folder_path = None
        self.title_label.setText("No book selected")
        self.author_label.setText("")
        self.narrator_label.setText("")
        self.duration_label.setText("")
        self.cover_label.setPixmap(QPixmap())
        self.path_label.setText("")
        self.open_folder_btn.setVisible(False)
        self._clear_categories()

    def refresh_categories(self):
        if self._book_id:
            self._populate_categories(self._book_id)

    # ── Private ───────────────────────────────────────────────────────────────

    def _populate(self, book):
        self._folder_path = book["folder_path"]
        self.title_label.setText(book["title"] or "Unknown Title")
        self.author_label.setText(book["author"] or "")
        narrator = book["narrator"] or ""
        self.narrator_label.setText(f"Narrated by {narrator}" if narrator else "")
        self.duration_label.setText(_format_duration(book["duration_s"] or 0))
        self.path_label.setText(book["folder_path"])

        drive_available = Path(book["folder_path"]).exists()
        self.open_folder_btn.setVisible(drive_available)

        # Cover art
        if book["cover_path"]:
            pix = QPixmap(book["cover_path"])
            if not pix.isNull():
                pix = pix.scaled(200, 200, Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
                self.cover_label.setPixmap(pix)
            else:
                self._set_placeholder_cover()
        else:
            self._set_placeholder_cover()

        self._populate_categories(book["id"])

    def _set_placeholder_cover(self):
        self.cover_label.setPixmap(_placeholder_cover(200))
        self.cover_label.setText("")

    def _clear_categories(self):
        while self.cat_container.count():
            item = self.cat_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _populate_categories(self, book_id: int):
        self._clear_categories()
        all_cats = db.get_all_categories()
        assigned = {c["id"] for c in db.get_categories_for_book(book_id)}

        for cat in all_cats:
            cb = QCheckBox(cat["name"])
            cb.setChecked(cat["id"] in assigned)
            cb.setStyleSheet(f"color: {cat['color']};")
            cat_id = cat["id"]
            cb.toggled.connect(lambda checked, bid=book_id, cid=cat_id:
                               self._toggle_category(bid, cid, checked))
            self.cat_container.addWidget(cb)

    def _toggle_category(self, book_id: int, category_id: int, checked: bool):
        if checked:
            db.assign_book_to_category(book_id, category_id)
        else:
            db.remove_book_from_category(book_id, category_id)
        self.categories_changed.emit()

    def _edit_title(self):
        if not self._book_id:
            return
        current = self.title_label.text()
        name, ok = QInputDialog.getText(self, "Edit Title", "Title:", text=current)
        if ok and name.strip():
            with db.get_connection() as conn:
                conn.execute("UPDATE books SET title = ? WHERE id = ?",
                             (name.strip(), self._book_id))
            self.title_label.setText(name.strip())
            self.title_changed.emit()

    def _open_in_finder(self):
        if self._folder_path and Path(self._folder_path).exists():
            subprocess.run(["open", "-R", self._folder_path])


def _format_duration(seconds: int) -> str:
    if not seconds:
        return ""
    h = seconds // 3600
    m = (seconds % 3600) // 60
    if h:
        return f"{h}h {m}m"
    return f"{m}m"


def _placeholder_cover(size: int) -> QPixmap:
    from PyQt6.QtGui import QPainter, QLinearGradient, QColor, QFont
    from PyQt6.QtCore import QRect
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
