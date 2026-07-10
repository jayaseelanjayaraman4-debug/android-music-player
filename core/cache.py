"""
JSON-backed cache of scanned tracks, keyed by path with mtime+size for
invalidation. Avoids re-scanning/re-tagging unchanged files on every
startup -- a full /sdcard/Music rescan can take several seconds on a
phone, this makes repeat launches near-instant.
"""
import json
import os
import time
from typing import Dict, List, Optional

from core.library import Track
from utils.logger import logger

CACHE_PATH = os.path.expanduser("~/termux-music-player/data/library_cache.json")


def _track_to_dict(track: Track, mtime: float, size: int) -> dict:
    return {
        "path": track.path, "title": track.title, "artist": track.artist,
        "album": track.album, "duration": track.duration,
        "mtime": mtime, "size": size,
    }


def load_cache() -> Dict[str, dict]:
    if not os.path.isfile(CACHE_PATH):
        return {}
    try:
        with open(CACHE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {entry["path"]: entry for entry in data.get("tracks", [])}
    except Exception as e:
        logger.warning(f"Failed to load library cache, ignoring it: {e}")
        return {}


def save_cache(entries: Dict[str, dict]):
    os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
    payload = {"version": 1, "saved_at": time.time(), "tracks": list(entries.values())}
    tmp_path = CACHE_PATH + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f)
        os.replace(tmp_path, CACHE_PATH)  # atomic swap, avoids corrupt cache on crash mid-write
    except Exception as e:
        logger.warning(f"Failed to save library cache: {e}")


def cache_entry_valid(entry: dict, path: str) -> bool:
    try:
        st = os.stat(path)
        return entry.get("mtime") == st.st_mtime and entry.get("size") == st.st_size
    except OSError:
        return False  # file gone -- invalid, will be dropped
