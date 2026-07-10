"""Scans local storage for audio files and extracts metadata offline via mutagen."""
import os
from dataclasses import dataclass, field
from typing import List, Optional

from mutagen import File as MutagenFile
from utils.logger import logger

SUPPORTED_EXTENSIONS = {".mp3", ".flac", ".wav", ".m4a", ".ogg"}


@dataclass
class Track:
    path: str
    title: str = "Unknown Title"
    artist: str = "Unknown Artist"
    album: str = "Unknown Album"
    duration: float = 0.0  # seconds

    @property
    def filename(self) -> str:
        return os.path.basename(self.path)


def extract_metadata(filepath: str) -> Track:
    """Reads tags safely; falls back to filename if tags are missing or corrupt."""
    track = Track(path=filepath, title=os.path.splitext(os.path.basename(filepath))[0])
    try:
        audio = MutagenFile(filepath, easy=True)
        if audio is None:
            logger.warning(f"Mutagen could not parse: {filepath}")
            return track

        if audio.tags:
            title = audio.tags.get("title", [None])[0]
            artist = audio.tags.get("artist", [None])[0]
            album = audio.tags.get("album", [None])[0]
            if title:
                track.title = title
            if artist:
                track.artist = artist
            if album:
                track.album = album

        if hasattr(audio, "info") and hasattr(audio.info, "length"):
            track.duration = float(audio.info.length)

    except Exception as e:
        logger.warning(f"Metadata extraction failed for {filepath}: {e}")

    return track


import os
from core.cache import load_cache, save_cache, cache_entry_valid, _track_to_dict
from utils.logger import logger

def scan_library(root_dir: str, recursive: bool = True, use_cache: bool = True,
                  progress_callback=None) -> List[Track]:
    """
    Cache-aware recursive scan. Unchanged files are read straight from
    cache (no mutagen re-parse); new/modified files are tagged fresh and
    the cache is updated. progress_callback(current, total) lets the UI
    show scan progress without blocking on the result.
    """
    if not os.path.isdir(root_dir):
        logger.error(f"Library path does not exist or is not a directory: {root_dir}")
        return []

    cache = load_cache() if use_cache else {}
    tracks: List[Track] = []
    new_cache: Dict[str, dict] = {}

    all_files = []
    walker = os.walk(root_dir) if recursive else [(root_dir, [], os.listdir(root_dir))]
    for dirpath, _, filenames in walker:
        for fname in filenames:
            if os.path.splitext(fname)[1].lower() in SUPPORTED_EXTENSIONS:
                all_files.append(os.path.join(dirpath, fname))

    total = len(all_files)
    for i, full_path in enumerate(all_files):
        try:
            if not os.access(full_path, os.R_OK):
                continue
            entry = cache.get(full_path)
            if entry and cache_entry_valid(entry, full_path):
                track = Track(path=full_path, title=entry["title"], artist=entry["artist"],
                               album=entry["album"], duration=entry["duration"])
            else:
                track = extract_metadata(full_path)

            st = os.stat(full_path)
            new_cache[full_path] = _track_to_dict(track, st.st_mtime, st.st_size)
            tracks.append(track)
        except Exception as e:
            logger.warning(f"Skipping unreadable file {full_path}: {e}")
        if progress_callback and (i % 25 == 0 or i == total - 1):
            progress_callback(i + 1, total)

    if use_cache:
        save_cache(new_cache)

    logger.info(f"Library scan complete: {len(tracks)} tracks ({total - len(new_cache.keys() & cache.keys())} newly tagged)")
    return tracks
