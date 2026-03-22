"""
ui/main_window.py — Main application window.
"""

import os
from pathlib import Path

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QSplitter,
    QToolBar, QFileDialog, QProgressDialog, QApplication,
    QStackedWidget, QListWidget, QListWidgetItem, QLabel,
    QLineEdit, QSizePolicy, QMenu, QMessageBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize, QRect
from PyQt6.QtGui import QPixmap, QIcon, QFont, QAction, QColor, QPainter, QLinearGradient

import db
import scanner
from ui.sidebar import SidebarWidget
from ui.book_panel import BookPanel


# ── Background scanner thread ─────────────────────────────────────────────────

class ScanWorker(QThread):
    progress = pyqtSignal(str)
    book_found = pyqtSignal(dict)
    finished = pyqtSignal(int)

    def __init__(self, root_path: str):
        super().__init__()
        self.root_path = root_path
        self._count = 0

    def run(self):
        drive_id = scanner.drive_id_for_path(self.root_path)
        drive_label = Path(self.root_path).parts[1] if len(Path(self.root_path).parts) > 1 else self.root_path
        db.upsert_drive(drive_id, drive_label)

        for result in scanner.scan_directory(self.root_path, self.progress.emit):
            book_id = db.upsert_book(result["book"])
            db.insert_book_files(book_id, result["files"])
            self._count += 1
            self.book_found.emit(result["book"])

        self.finished.emit(self._count)


# ── Book grid / list views ────────────────────────────────────────────────────

class BookGridWidget(QListWidget):
    book_selected = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setViewMode(QListWidget.ViewMode.IconMode)
        self.setIconSize(QSize(120, 120))
        self.setGridSize(QSize(150, 170))
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.setMovement(QListWidget.Movement.Static)
        self.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.setWordWrap(True)
        self.currentItemChanged.connect(self._on_selection)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context_menu)

    def load_books(self, books):
        self.clear()
        for book in books:
            item = QListWidgetItem()
            item.setText(book["title"] or "Unknown")
            item.setData(Qt.ItemDataRole.UserRole, dict(book))
            item.setToolTip(f"{book['title']}\n{book['author'] or ''}")

            if book["cover_path"] and os.path.exists(book["cover_path"]):
                pix = QPixmap(book["cover_path"]).scaled(
                    120, 120,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                item.setIcon(QIcon(pix))
            else:
                item.setIcon(QIcon(_placeholder_cover(120)))

            self.addItem(item)

    def _on_selection(self, current, _):
        if current:
            self.book_selected.emit(current.data(Qt.ItemDataRole.UserRole))

    def _context_menu(self, pos):
        item = self.itemAt(pos)
        if not item:
            return
        book = item.data(Qt.ItemDataRole.UserRole)
        _show_book_context_menu(self, pos, book)


class BookListWidget(QListWidget):
    book_selected = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setIconSize(QSize(48, 48))
        self.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.currentItemChanged.connect(self._on_selection)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context_menu)

    def load_books(self, books):
        self.clear()
        for book in books:
            item = QListWidgetItem()
            author = book["author"] or "Unknown Author"
            item.setText(f"{book['title'] or 'Unknown'}  —  {author}")
            item.setData(Qt.ItemDataRole.UserRole, dict(book))

            if book["cover_path"] and os.path.exists(book["cover_path"]):
                pix = QPixmap(book["cover_path"]).scaled(
                    48, 48,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                item.setIcon(QIcon(pix))

            self.addItem(item)

    def _on_selection(self, current, _):
        if current:
            self.book_selected.emit(current.data(Qt.ItemDataRole.UserRole))

    def _context_menu(self, pos):
        item = self.itemAt(pos)
        if not item:
            return
        book = item.data(Qt.ItemDataRole.UserRole)
        _show_book_context_menu(self, pos, book)


def _placeholder_cover(size: int) -> QPixmap:
    from PyQt6.QtGui import QPainter, QLinearGradient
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


def _show_book_context_menu(widget, pos, book):
    menu = QMenu(widget)
    all_cats = db.get_all_categories()
    assigned = {c["id"] for c in db.get_categories_for_book(book["id"])}

    if all_cats:
        cat_menu = menu.addMenu("Add to Category")
        remove_menu = menu.addMenu("Remove from Category")
        for cat in all_cats:
            a = cat_menu.addAction(cat["name"])
            a.setData(("add", cat["id"]))
            a = remove_menu.addAction(cat["name"])
            a.setData(("remove", cat["id"]))

    menu.addSeparator()
    delete_action = menu.addAction("Remove from Catalogue")

    action = menu.exec(widget.mapToGlobal(pos))
    if action and action == delete_action:
        # Get all selected books, not just the right-clicked one
        selected = widget.selectedItems()
        books = [i.data(Qt.ItemDataRole.UserRole) for i in selected] if selected else [book]
        count = len(books)
        label = f"{count} books" if count > 1 else f"'{books[0]['title']}'"
        reply = QMessageBox.question(
            widget, "Remove Books",
            f"Remove {label} from the catalogue?\n(Files on disk will not be deleted.)"
        )
        if reply == QMessageBox.StandardButton.Yes:
            for b in books:
                db.delete_book(b["id"])
            w = widget
            while w:
                if hasattr(w, "load_current_view"):
                    w.load_current_view()
                    break
                w = w.parent()

    elif action and action.data():
        op, cat_id = action.data()
        selected = widget.selectedItems()
        books = [i.data(Qt.ItemDataRole.UserRole) for i in selected] if selected else [book]
        for b in books:
            if op == "add":
                db.assign_book_to_category(b["id"], cat_id)
            else:
                db.remove_book_from_category(b["id"], cat_id)
        w = widget
        while w:
            if hasattr(w, "load_current_view"):
                w.load_current_view()
                break
            w = w.parent()


# ── Main window ───────────────────────────────────────────────────────────────

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Audiobook Manager")
        self.resize(1100, 700)
        self._current_category_id = None
        self._view_mode = "grid"  # "grid" | "list"

        db.init_db()
        self._setup_ui()
        self.load_current_view()

    def _setup_ui(self):
        # ── Toolbar ───────────────────────────────────────────────────────────
        toolbar = QToolBar()
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(18, 18))
        self.addToolBar(toolbar)

        scan_action = QAction("＋ Scan Folder", self)
        scan_action.triggered.connect(self._start_scan)
        toolbar.addAction(scan_action)

        toolbar.addSeparator()

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search books…")
        self.search_box.setMaximumWidth(250)
        self.search_box.textChanged.connect(self._on_search)
        toolbar.addWidget(self.search_box)

        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        toolbar.addWidget(spacer)

        self.grid_action = QAction("⊞ Grid", self)
        self.grid_action.setCheckable(True)
        self.grid_action.setChecked(True)
        self.grid_action.triggered.connect(lambda: self._set_view_mode("grid"))
        toolbar.addAction(self.grid_action)

        self.list_action = QAction("☰ List", self)
        self.list_action.setCheckable(True)
        self.list_action.triggered.connect(lambda: self._set_view_mode("list"))
        toolbar.addAction(self.list_action)

        # ── Central layout ────────────────────────────────────────────────────
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(splitter)

        # Sidebar
        self.sidebar = SidebarWidget()
        self.sidebar.selection_changed.connect(self._on_sidebar_selection)
        self.sidebar.rescan_requested.connect(self._start_scan)
        splitter.addWidget(self.sidebar)

        # Book views (stacked)
        self.book_stack = QStackedWidget()
        self.grid_view = BookGridWidget()
        self.list_view = BookListWidget()
        self.book_stack.addWidget(self.grid_view)
        self.book_stack.addWidget(self.list_view)
        self.grid_view.book_selected.connect(self._on_book_selected)
        self.list_view.book_selected.connect(self._on_book_selected)
        splitter.addWidget(self.book_stack)

        # Detail panel
        self.book_panel = BookPanel()
        self.book_panel.categories_changed.connect(self.load_current_view)
        self.book_panel.title_changed.connect(self.load_current_view)
        splitter.addWidget(self.book_panel)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 0)
        splitter.setSizes([200, 650, 250])

        # Delete key shortcut
        delete_shortcut = QAction(self)
        delete_shortcut.setShortcut("Backspace")
        delete_shortcut.triggered.connect(self._delete_selected_books)
        self.addAction(delete_shortcut)

    # ── View loading ──────────────────────────────────────────────────────────

    def load_current_view(self):
        query = self.search_box.text().strip()
        if query:
            books = db.search_books(query)
        elif self._current_category_id == "uncategorized":
            books = db.get_uncategorized_books()
        elif self._current_category_id is not None:
            books = db.get_books_in_category(self._current_category_id)
        else:
            books = db.get_all_books()

        self.grid_view.load_books(books)
        self.list_view.load_books(books)
        self.sidebar.set_book_count(len(db.get_all_books()))
        self.sidebar.refresh()

    def _set_view_mode(self, mode: str):
        self._view_mode = mode
        if mode == "grid":
            self.book_stack.setCurrentWidget(self.grid_view)
            self.grid_action.setChecked(True)
            self.list_action.setChecked(False)
        else:
            self.book_stack.setCurrentWidget(self.list_view)
            self.list_action.setChecked(True)
            self.grid_action.setChecked(False)

    # ── Signals ───────────────────────────────────────────────────────────────

    def _on_sidebar_selection(self, category_id):
        self._current_category_id = category_id
        self.book_panel.clear()
        self.load_current_view()

    def _on_book_selected(self, book: dict):
        view = self.grid_view if self._view_mode == "grid" else self.list_view
        selected = view.selectedItems()
        if len(selected) > 1:
            self.book_panel.show_selection_count(len(selected))
        else:
            self.book_panel.show_book(book)

    def _on_search(self, text: str):
        self.load_current_view()

    # ── Scanning ──────────────────────────────────────────────────────────────

    def _delete_selected_books(self):
        view = self.grid_view if self._view_mode == "grid" else self.list_view
        selected = view.selectedItems()
        if not selected:
            return
        books = [i.data(Qt.ItemDataRole.UserRole) for i in selected]
        count = len(books)
        label = f"{count} books" if count > 1 else f"'{books[0]['title']}'"
        reply = QMessageBox.question(
            self, "Remove Books",
            f"Remove {label} from the catalogue?\n(Files on disk will not be deleted.)"
        )
        if reply == QMessageBox.StandardButton.Yes:
            for b in books:
                db.delete_book(b["id"])
            self.book_panel.clear()
            self.load_current_view()

    def _start_scan(self):
        path = QFileDialog.getExistingDirectory(self, "Select Drive or Folder to Scan")
        if not path:
            return

        self._progress = QProgressDialog("Scanning…", "Cancel", 0, 0, self)
        self._progress.setWindowTitle("Scanning for Audiobooks")
        self._progress.setWindowModality(Qt.WindowModality.WindowModal)
        self._progress.show()

        self._worker = ScanWorker(path)
        self._worker.progress.connect(
            lambda msg: self._progress.setLabelText(f"Scanning…\n{msg[-60:]}")
        )
        self._worker.book_found.connect(lambda _: self.load_current_view())
        self._worker.finished.connect(self._on_scan_finished)
        self._progress.canceled.connect(self._worker.terminate)
        self._worker.start()

    def _on_scan_finished(self, count: int):
        self._progress.close()
        self.load_current_view()
        QMessageBox.information(self, "Scan Complete", f"Found {count} audiobook(s).")
