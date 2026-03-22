"""
scanner.py — Scans directories for audiobooks and extracts metadata.
Handles both single-file and multi-file-per-folder patterns.
"""
from __future__ import annotations

import os
import hashlib
from pathlib import Path
from typing import Generator

from mutagen import File as MutagenFile
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4
from mutagen.flac import FLAC
from mutagen.oggvorbis import OggVorbis
from mutagen.oggopus import OggOpus

AUDIO_EXTENSIONS = {".m4b", ".mp3", ".aac", ".flac", ".ogg", ".opus"}
COVER_FILENAMES = {"cover.jpg", "cover.jpeg", "cover.png", "folder.jpg", "folder.jpeg", "folder.png"}


def _is_real_audio_file(filename: str) -> bool:
    """Exclude macOS metadata shadow files (._filename) and hidden files."""
    if filename.startswith('._') or filename.startswith('.'):
        return False
    return Path(filename).suffix.lower() in AUDIO_EXTENSIONS


def _files_are_multipart(folder: Path, audio_files: list[str], dirnames: list[str]) -> bool:
    """
    If the folder contains no subfolders -> all audio files = one book.
    If the folder contains subfolders -> each audio file = standalone book.
    """
    return len(dirnames) == 0


def drive_id_for_path(path: str) -> str:
    """Generate a stable ID for a drive based on its mount point."""
    mount = _get_mount_point(path)
    return hashlib.md5(mount.encode()).hexdigest()[:12]


def _get_mount_point(path: str) -> str:
    p = Path(path).resolve()
    while not p.is_mount():
        p = p.parent
    return str(p)


def scan_directory_verbose(root: str) -> None:
    """
    Debug mode: print every file found, what it was grouped into, and what was skipped.
    """
    root_path = Path(root).resolve()
    print(f"\n{'='*60}")
    print(f"SCANNING: {root_path}")
    print(f"{'='*60}\n")

    for dirpath, dirnames, filenames in os.walk(root_path):
        dirnames[:] = [d for d in sorted(dirnames) if not d.startswith('.')]
        folder = Path(dirpath)

        audio_files = sorted([f for f in filenames if _is_real_audio_file(f)])
        shadow_files = sorted([f for f in filenames if f.startswith('._') and Path(f[2:]).suffix.lower() in AUDIO_EXTENSIONS])
        skipped_files = sorted([f for f in filenames if not _is_real_audio_file(f) and not f.startswith('.') and f not in shadow_files])

        if not audio_files and not skipped_files and not shadow_files:
            continue

        print(f"📁 FOLDER: {folder}")

        if shadow_files:
            print(f"  🚫 SKIPPED (macOS metadata files):")
            for f in shadow_files:
                print(f"      — {f}")

        if audio_files:
            if _files_are_multipart(folder, audio_files, dirnames):
                print(f"  ✅ GROUPED AS ONE BOOK ({len(audio_files)} parts):")
                for f in audio_files:
                    print(f"      🎧 {f}")
            else:
                print(f"  ✅ INDIVIDUAL BOOKS ({len(audio_files)} separate books):")
                for f in audio_files:
                    print(f"      📖 {f}")

        if skipped_files:
            print(f"  ⏭  IGNORED (not audio):")
            for f in skipped_files:
                print(f"      — {f}")
        print()


def scan_directory(root: str, progress_callback=None) -> Generator[dict, None, None]:
    """
    Walk root directory and yield one book dict per audiobook found.
    - Filters macOS ._metadata files
    - Multi-part folders (numbered files) = one book
    - Folders with standalone files = one book per file
    - Skips hidden folders
    """
    root_path = Path(root).resolve()
    drive = drive_id_for_path(str(root_path))

    for dirpath, dirnames, filenames in os.walk(root_path):
        dirnames[:] = [d for d in sorted(dirnames) if not d.startswith('.')]
        folder = Path(dirpath)

        audio_files = sorted([f for f in filenames if _is_real_audio_file(f)])
        if not audio_files:
            continue

        if progress_callback:
            progress_callback(str(folder))

        if _files_are_multipart(folder, audio_files, dirnames):
            book = _build_book(folder, audio_files, drive)
            if book:
                yield book
        else:
            # Each file is its own book
            for filename in audio_files:
                book = _build_book(folder, [filename], drive, use_filename_as_title=True)
                if book:
                    yield book


def _build_book(folder: Path, audio_files: list[str], drive_id: str, use_filename_as_title: bool = False) -> dict | None:
    files_with_meta = []
    total_duration = 0

    for i, filename in enumerate(audio_files):
        filepath = folder / filename
        meta = _extract_file_metadata(filepath)
        if meta:
            total_duration += meta.get("duration_s", 0)
            files_with_meta.append({
                "path": str(filepath),
                "part_num": i,
                "duration_s": meta.get("duration_s", 0),
            })

    if not files_with_meta:
        return None

    first_meta = _extract_file_metadata(folder / audio_files[0]) or {}
    cover_path = _find_cover(folder, folder / audio_files[0])

    if use_filename_as_title:
        # Strip extension and leading track numbers for cleaner title
        import re
        stem = Path(audio_files[0]).stem
        title = re.sub(r'^[\d\s\-_.]+', '', stem).strip() or stem
        folder_key = str(folder / audio_files[0])  # unique key per file
    else:
        title = (
            first_meta.get("album")
            or first_meta.get("title")
            or folder.name
        )
        folder_key = str(folder)

    author = first_meta.get("artist") or first_meta.get("album_artist") or ""
    narrator = first_meta.get("composer") or ""

    return {
        "book": {
            "title": title,
            "author": author,
            "narrator": narrator,
            "duration_s": total_duration,
            "folder_path": folder_key,
            "drive_id": drive_id,
            "cover_path": cover_path,
        },
        "files": files_with_meta,
    }


def _extract_file_metadata(filepath: Path) -> dict | None:
    try:
        audio = MutagenFile(filepath, easy=True)
        if audio is None:
            return None

        def get_tag(keys):
            for k in keys:
                val = audio.tags.get(k) if audio.tags else None
                if val:
                    return val[0] if isinstance(val, list) else str(val)
            return ""

        duration_s = int(audio.info.length) if hasattr(audio, "info") else 0

        return {
            "title":       get_tag(["title", "TIT2"]),
            "album":       get_tag(["album", "TALB"]),
            "artist":      get_tag(["artist", "TPE1"]),
            "album_artist":get_tag(["albumartist", "TPE2"]),
            "composer":    get_tag(["composer", "TCOM"]),
            "duration_s":  duration_s,
        }
    except Exception:
        return None


def _find_cover(folder: Path, first_audio_file: Path) -> str | None:
    # Check folder for image files
    for name in COVER_FILENAMES:
        candidate = folder / name
        if candidate.exists():
            return str(candidate)

    # Check for any image in the folder
    for f in folder.iterdir():
        if f.suffix.lower() in {".jpg", ".jpeg", ".png"} and not f.name.startswith(".cover_cache"):
            return str(f)

    # Try to extract embedded cover art and cache it
    return _extract_embedded_cover(first_audio_file, folder)


def _extract_embedded_cover(filepath: Path, folder: Path) -> str | None:
    cache_path = folder / f".cover_cache_{filepath.stem}.jpg"
    if cache_path.exists():
        return str(cache_path)
    try:
        audio = MutagenFile(filepath)
        if audio is None:
            return None

        artwork = None

        # MP4 / M4B
        if hasattr(audio, "tags") and audio.tags and "covr" in audio.tags:
            artwork = bytes(audio.tags["covr"][0])

        # MP3 ID3
        elif hasattr(audio, "tags") and audio.tags:
            for key in audio.tags.keys():
                if key.startswith("APIC"):
                    artwork = audio.tags[key].data
                    break

        # FLAC
        elif isinstance(audio, FLAC) and audio.pictures:
            artwork = audio.pictures[0].data

        if artwork:
            cache_path.write_bytes(artwork)
            return str(cache_path)

    except Exception:
        pass
    return None
