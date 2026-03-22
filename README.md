# Audiobook Manager

A macOS desktop app to catalogue audiobooks across drives and organise them into custom categories.

## Setup

### Requirements
- Python 3.10+
- macOS

### Install dependencies

```bash
cd audiobook_manager
pip install -r requirements.txt
```

### Run

```bash
python main.py
```

## Usage

### Scanning
- Click **＋ Scan Folder** in the toolbar or sidebar to scan a drive or folder.
- The app detects `.m4b`, `.mp3`, `.aac`, `.flac`, `.ogg`, `.opus` files.
- Multi-file audiobooks (one folder = one book) and single-file books are both detected.
- The catalogue persists even when drives are unplugged. Re-scan when reconnected to update.

### Catalogue
- The database is stored at `~/.audiobook_manager/catalogue.db`.
- Cover art is extracted from file tags or folder images automatically.

### Categories
- Click **+** in the sidebar to create a category (genre, topic, priority, etc.)
- Right-click a category to rename, change its colour, or delete it.
- Drag categories in the sidebar to reorder them.
- A book can belong to multiple categories simultaneously.

### Assigning books to categories
Three ways:
1. **Detail panel** — click a book, use the checkboxes in the right panel.
2. **Right-click** — right-click any book → Add to Category / Remove from Category.
3. *(Drag-and-drop onto sidebar coming in a future update)*

### Views
Toggle between **Grid** (cover art tiles) and **List** (compact rows) using the toolbar buttons.

## Project Structure

```
audiobook_manager/
├── main.py           # Entry point + app styles
├── db.py             # SQLite catalogue layer
├── scanner.py        # Drive scanning + metadata extraction
├── requirements.txt
└── ui/
    ├── main_window.py  # Main window, toolbar, scan worker
    ├── sidebar.py      # Category sidebar
    └── book_panel.py   # Book detail / category assignment panel
```
