"""
main.py — Entry point for Audiobook Manager.
"""

import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Audiobook Manager")
    app.setOrganizationName("AudiobookManager")

    # Dark style
    app.setStyleSheet("""
        QMainWindow, QWidget {
            background-color: #1e1e1e;
            color: #e0e0e0;
        }
        QListWidget {
            background-color: #1e1e1e;
            border: none;
            color: #e0e0e0;
        }
        QListWidget::item:selected {
            background-color: #3a3a5c;
            border-radius: 6px;
        }
        QListWidget::item:hover {
            background-color: #2a2a3a;
            border-radius: 6px;
        }
        QToolBar {
            background-color: #252525;
            border-bottom: 1px solid #333;
            padding: 4px;
            spacing: 4px;
        }
        QToolButton {
            background: transparent;
            border: none;
            padding: 4px 8px;
            border-radius: 4px;
            color: #e0e0e0;
        }
        QToolButton:hover {
            background-color: #3a3a3a;
        }
        QToolButton:checked {
            background-color: #3a3a5c;
        }
        QLineEdit {
            background-color: #2a2a2a;
            border: 1px solid #444;
            border-radius: 6px;
            padding: 4px 8px;
            color: #e0e0e0;
        }
        QPushButton {
            background-color: #2a2a3a;
            border: 1px solid #444;
            border-radius: 6px;
            padding: 6px 12px;
            color: #e0e0e0;
        }
        QPushButton:hover {
            background-color: #3a3a5c;
        }
        QScrollArea {
            background: transparent;
            border: none;
        }
        QSplitter::handle {
            background-color: #333;
            width: 1px;
        }
        QLabel {
            color: #e0e0e0;
        }
        QCheckBox {
            color: #e0e0e0;
        }
        QCheckBox::indicator:checked {
            background-color: #5B8CFF;
            border-radius: 3px;
        }
        QMenu {
            background-color: #2a2a2a;
            border: 1px solid #444;
            color: #e0e0e0;
        }
        QMenu::item:selected {
            background-color: #3a3a5c;
        }
        QProgressDialog {
            background-color: #1e1e1e;
            color: #e0e0e0;
        }
    """)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
