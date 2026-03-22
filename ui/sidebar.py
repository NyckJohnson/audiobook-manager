"""
ui/sidebar.py — Left sidebar with All Books, drive list, and user categories.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QListWidget, QListWidgetItem, QInputDialog, QMenu, QSizePolicy,
    QColorDialog, QFrame
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QFont

import db


class SidebarWidget(QWidget):
    selection_changed = pyqtSignal(object)  # emits None (all), or category_id (int)
    rescan_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(180)
        self.setMaximumWidth(280)
        self._current_category_id = None
        self._setup_ui()
        self.refresh()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.setSpacing(0)

        # App title
        title = QLabel("Audiobooks")
        title.setFont(QFont("SF Pro Display", 16, QFont.Weight.Bold))
        title.setContentsMargins(16, 4, 16, 12)
        layout.addWidget(title)

        # ── Library section ───────────────────────────────────────────────────
        layout.addWidget(self._section_label("LIBRARY"))

        self.all_books_item = self._make_static_item("All Books", "📚")
        self.library_list = QListWidget()
        self.library_list.setFrameShape(QFrame.Shape.NoFrame)
        self.library_list.addItem(self.all_books_item)
        self.uncategorized_item = self._make_static_item("Uncategorized", "🏷")
        self.library_list.addItem(self.uncategorized_item)
        self.library_list.setCurrentItem(self.all_books_item)
        self.library_list.setFixedHeight(72)
        self.library_list.currentItemChanged.connect(self._on_library_selection)
        layout.addWidget(self.library_list)

        layout.addSpacing(8)

        # ── Categories section ────────────────────────────────────────────────
        cat_header = QHBoxLayout()
        cat_header.setContentsMargins(16, 0, 8, 0)
        cat_label = self._section_label("CATEGORIES")
        cat_header.addWidget(cat_label)
        cat_header.addStretch()
        add_btn = QPushButton("+")
        add_btn.setFixedSize(22, 22)
        add_btn.setToolTip("New category")
        add_btn.setFlat(True)
        add_btn.clicked.connect(self._add_category)
        cat_header.addWidget(add_btn)
        layout.addLayout(cat_header)

        self.cat_list = QListWidget()
        self.cat_list.setFrameShape(QFrame.Shape.NoFrame)
        self.cat_list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.cat_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.cat_list.customContextMenuRequested.connect(self._category_context_menu)
        self.cat_list.currentItemChanged.connect(self._on_category_selection)
        self.cat_list.model().rowsMoved.connect(self._on_categories_reordered)
        layout.addWidget(self.cat_list, stretch=1)

        layout.addSpacing(8)

        # ── Scan button ───────────────────────────────────────────────────────
        scan_btn = QPushButton("＋ Scan Drive / Folder")
        scan_btn.setContentsMargins(8, 4, 8, 4)
        scan_btn.clicked.connect(self.rescan_requested.emit)
        layout.addWidget(scan_btn)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _section_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setContentsMargins(16, 4, 16, 2)
        font = QFont()
        font.setPointSize(9)
        font.setWeight(QFont.Weight.Bold)
        lbl.setFont(font)
        lbl.setStyleSheet("color: #888;")
        return lbl

    def _make_static_item(self, text: str, icon: str = "") -> QListWidgetItem:
        item = QListWidgetItem(f"  {icon}  {text}" if icon else f"  {text}")
        item.setData(Qt.ItemDataRole.UserRole, None)
        return item

    # ── Data ──────────────────────────────────────────────────────────────────

    def refresh(self):
        self.cat_list.clear()
        for cat in db.get_all_categories():
            item = QListWidgetItem(f"  ●  {cat['name']}")
            item.setData(Qt.ItemDataRole.UserRole, cat["id"])
            item.setForeground(QColor(cat["color"]))
            self.cat_list.addItem(item)

    def set_book_count(self, count: int):
        self.all_books_item.setText(f"  📚  All Books  ({count})")
        uncat = db.get_uncategorized_count()
        self.uncategorized_item.setText(f"  🏷  Uncategorized  ({uncat})")

    # ── Selection ─────────────────────────────────────────────────────────────

    def _on_library_selection(self, current, _previous):
        if current:
            self.cat_list.clearSelection()
            self._current_category_id = None
            if current is self.uncategorized_item:
                self.selection_changed.emit("uncategorized")
            else:
                self.selection_changed.emit(None)

    def _on_category_selection(self, current, _previous):
        if current:
            self.library_list.clearSelection()
            cat_id = current.data(Qt.ItemDataRole.UserRole)
            self._current_category_id = cat_id
            self.selection_changed.emit(cat_id)

    # ── Category CRUD ─────────────────────────────────────────────────────────

    def _add_category(self):
        name, ok = QInputDialog.getText(self, "New Category", "Category name:")
        if ok and name.strip():
            db.create_category(name.strip())
            self.refresh()

    def _category_context_menu(self, pos):
        item = self.cat_list.itemAt(pos)
        if not item:
            return
        cat_id = item.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self)
        rename_action = menu.addAction("Rename")
        color_action = menu.addAction("Change Color")
        menu.addSeparator()
        delete_action = menu.addAction("Delete Category")

        action = menu.exec(self.cat_list.mapToGlobal(pos))
        if action == rename_action:
            self._rename_category(cat_id, item)
        elif action == color_action:
            self._change_category_color(cat_id)
        elif action == delete_action:
            db.delete_category(cat_id)
            self.refresh()
            self.selection_changed.emit(None)

    def _rename_category(self, cat_id: int, item: QListWidgetItem):
        with db.get_connection() as conn:
            row = conn.execute("SELECT name FROM categories WHERE id = ?", (cat_id,)).fetchone()
        old_name = row["name"] if row else ""
        name, ok = QInputDialog.getText(self, "Rename Category", "New name:", text=old_name)
        if ok and name.strip():
            db.rename_category(cat_id, name.strip())
            self.refresh()

    def _change_category_color(self, cat_id: int):
        color = QColorDialog.getColor(parent=self)
        if color.isValid():
            with db.get_connection() as conn:
                conn.execute("UPDATE categories SET color = ? WHERE id = ?",
                             (color.name(), cat_id))
            self.refresh()

    def _on_categories_reordered(self):
        ids = [
            self.cat_list.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.cat_list.count())
        ]
        db.reorder_categories(ids)
