"""
Manages the collection of saved .m3u playlists in playlists/, distinct
from the live playback Queue. Lets the TUI list, load, create, and
delete named playlists.
"""
import os
from typing import List

from core.playlist import Queue
from utils.logger import logger

PLAYLIST_DIR = os.path.expanduser("~/termux-music-player/playlists")


def ensure_playlist_dir():
    os.makedirs(PLAYLIST_DIR, exist_ok=True)


def list_playlists() -> List[str]:
    ensure_playlist_dir()
    try:
        return sorted(f[:-4] for f in os.listdir(PLAYLIST_DIR) if f.lower().endswith(".m3u"))
    except Exception as e:
        logger.warning(f"Failed to list playlists: {e}")
        return []


def save_playlist(name: str, queue: Queue):
    ensure_playlist_dir()
    safe_name = "".join(c for c in name if c.isalnum() or c in " _-").strip() or "untitled"
    path = os.path.join(PLAYLIST_DIR, f"{safe_name}.m3u")
    queue.export_m3u(path)
    return safe_name


def load_playlist(name: str) -> Queue:
    path = os.path.join(PLAYLIST_DIR, f"{name}.m3u")
    return Queue.from_m3u(path)


def delete_playlist(name: str) -> bool:
    path = os.path.join(PLAYLIST_DIR, f"{name}.m3u")
    try:
        os.remove(path)
        logger.info(f"Deleted playlist: {name}")
        return True
    except Exception as e:
        logger.warning(f"Failed to delete playlist {name}: {e}")
        return False
