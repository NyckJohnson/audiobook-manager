"""
db.py — SQLite catalogue for audiobook manager.
All catalogue data persists regardless of drive availability.
"""

import sqlite3
import os
from pathlib import Path

DB_PATH = Path.home() / ".audiobook_manager" / "catalogue.db"


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS books (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                title       TEXT NOT NULL,
                author      TEXT,
                narrator    TEXT,
                duration_s  INTEGER,
                folder_path TEXT NOT NULL UNIQUE,
                drive_id    TEXT,
                cover_path  TEXT,
                added_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS book_files (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id  INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                path     TEXT NOT NULL UNIQUE,
                part_num INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS categories (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                name       TEXT NOT NULL UNIQUE,
                color      TEXT DEFAULT '#5B8CFF',
                sort_order INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS book_categories (
                book_id     INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
                category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
                PRIMARY KEY (book_id, category_id)
            );

            CREATE TABLE IF NOT EXISTS drives (
                id         TEXT PRIMARY KEY,
                label      TEXT,
                last_seen  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)


# ── Books ──────────────────────────────────────────────────────────────────────

def upsert_book(book: dict) -> int:
    """Insert or update a book by folder_path. Returns book id."""
    with get_connection() as conn:
        cur = conn.execute("""
            INSERT INTO books (title, author, narrator, duration_s, folder_path, drive_id, cover_path)
            VALUES (:title, :author, :narrator, :duration_s, :folder_path, :drive_id, :cover_path)
            ON CONFLICT(folder_path) DO UPDATE SET
                title      = excluded.title,
                author     = excluded.author,
                narrator   = excluded.narrator,
                duration_s = excluded.duration_s,
                drive_id   = excluded.drive_id,
                cover_path = excluded.cover_path
        """, book)
        conn.execute("DELETE FROM book_files WHERE book_id = (SELECT id FROM books WHERE folder_path = ?)",
                     (book["folder_path"],))
        book_id = cur.lastrowid or get_book_by_folder(book["folder_path"])["id"]
        return book_id


def insert_book_files(book_id: int, files: list[dict]):
    with get_connection() as conn:
        conn.executemany(
            "INSERT OR IGNORE INTO book_files (book_id, path, part_num) VALUES (?, ?, ?)",
            [(book_id, f["path"], f["part_num"]) for f in files]
        )


def get_uncategorized_books() -> list[sqlite3.Row]:
    with get_connection() as conn:
        return conn.execute("""
            SELECT b.*, NULL as category_ids
            FROM books b
            LEFT JOIN book_categories bc ON bc.book_id = b.id
            WHERE bc.book_id IS NULL
            ORDER BY b.title COLLATE NOCASE
        """).fetchall()

def get_uncategorized_count() -> int:
    with get_connection() as conn:
        return conn.execute("""
            SELECT COUNT(*) FROM books b
            LEFT JOIN book_categories bc ON bc.book_id = b.id
            WHERE bc.book_id IS NULL
        """).fetchone()[0]

def get_all_books() -> list[sqlite3.Row]:
    with get_connection() as conn:
        return conn.execute("""
            SELECT b.*, GROUP_CONCAT(bc.category_id) as category_ids
            FROM books b
            LEFT JOIN book_categories bc ON bc.book_id = b.id
            GROUP BY b.id
            ORDER BY b.title COLLATE NOCASE
        """).fetchall()


def get_books_in_category(category_id: int) -> list[sqlite3.Row]:
    with get_connection() as conn:
        return conn.execute("""
            SELECT b.*, GROUP_CONCAT(bc.category_id) as category_ids
            FROM books b
            JOIN book_categories bc ON bc.book_id = b.id
            WHERE bc.category_id = ?
            GROUP BY b.id
            ORDER BY b.title COLLATE NOCASE
        """, (category_id,)).fetchall()


def get_book_by_folder(folder_path: str) -> sqlite3.Row:
    with get_connection() as conn:
        return conn.execute("SELECT * FROM books WHERE folder_path = ?", (folder_path,)).fetchone()


def get_book_files(book_id: int) -> list[sqlite3.Row]:
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM book_files WHERE book_id = ? ORDER BY part_num, path",
            (book_id,)
        ).fetchall()


def delete_book(book_id: int):
    with get_connection() as conn:
        conn.execute("DELETE FROM books WHERE id = ?", (book_id,))


def search_books(query: str) -> list[sqlite3.Row]:
    q = f"%{query}%"
    with get_connection() as conn:
        return conn.execute("""
            SELECT b.*, GROUP_CONCAT(bc.category_id) as category_ids
            FROM books b
            LEFT JOIN book_categories bc ON bc.book_id = b.id
            WHERE b.title LIKE ? OR b.author LIKE ? OR b.narrator LIKE ?
            GROUP BY b.id
            ORDER BY b.title COLLATE NOCASE
        """, (q, q, q)).fetchall()


# ── Categories ─────────────────────────────────────────────────────────────────

def get_all_categories() -> list[sqlite3.Row]:
    with get_connection() as conn:
        return conn.execute("SELECT * FROM categories ORDER BY sort_order, name COLLATE NOCASE").fetchall()


def create_category(name: str, color: str = "#5B8CFF") -> int:
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO categories (name, color) VALUES (?, ?)", (name, color)
        )
        return cur.lastrowid


def rename_category(category_id: int, name: str):
    with get_connection() as conn:
        conn.execute("UPDATE categories SET name = ? WHERE id = ?", (name, category_id))


def delete_category(category_id: int):
    with get_connection() as conn:
        conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))


def reorder_categories(ordered_ids: list[int]):
    with get_connection() as conn:
        conn.executemany(
            "UPDATE categories SET sort_order = ? WHERE id = ?",
            [(i, cat_id) for i, cat_id in enumerate(ordered_ids)]
        )


# ── Book ↔ Category ────────────────────────────────────────────────────────────

def assign_book_to_category(book_id: int, category_id: int):
    with get_connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO book_categories (book_id, category_id) VALUES (?, ?)",
            (book_id, category_id)
        )


def remove_book_from_category(book_id: int, category_id: int):
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM book_categories WHERE book_id = ? AND category_id = ?",
            (book_id, category_id)
        )


def get_categories_for_book(book_id: int) -> list[sqlite3.Row]:
    with get_connection() as conn:
        return conn.execute("""
            SELECT c.* FROM categories c
            JOIN book_categories bc ON bc.category_id = c.id
            WHERE bc.book_id = ?
        """, (book_id,)).fetchall()


# ── Drives ─────────────────────────────────────────────────────────────────────

def upsert_drive(drive_id: str, label: str):
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO drives (id, label) VALUES (?, ?)
            ON CONFLICT(id) DO UPDATE SET label = excluded.label, last_seen = CURRENT_TIMESTAMP
        """, (drive_id, label))


def get_all_drives() -> list[sqlite3.Row]:
    with get_connection() as conn:
        return conn.execute("SELECT * FROM drives ORDER BY label COLLATE NOCASE").fetchall()
