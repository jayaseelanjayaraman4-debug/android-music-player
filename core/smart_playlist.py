"""
Smart offline playlist generator.
Analyzes play history from stats.json and generates
playlists automatically based on listening patterns.
No internet, no external API needed.
"""
import os
import time
from typing import List
from core.library import Track
from core.stats import _load, get_top_tracks, get_recent_tracks
from core.playlist_manager import save_playlist
from core.playlist import Queue
from utils.logger import logger


def _tracks_from_paths(
    paths: List[str],
    library: List[Track]
) -> List[Track]:
    """Matches stat paths to library Track objects."""
    path_map = {t.path: t for t in library}
    result   = []
    for p in paths:
        if p in path_map and os.path.isfile(p):
            result.append(path_map[p])
    return result


def generate_top_played(
    library: List[Track], limit: int = 30
) -> List[Track]:
    """Your most played songs of all time."""
    top   = get_top_tracks(limit)
    paths = [t["path"] for t in top]
    return _tracks_from_paths(paths, library)


def generate_recently_played(
    library: List[Track], limit: int = 30
) -> List[Track]:
    """Songs you listened to recently."""
    recent = get_recent_tracks(limit)
    paths  = [t["path"] for t in recent]
    return _tracks_from_paths(paths, library)


def generate_never_played(
    library: List[Track], limit: int = 30
) -> List[Track]:
    """Songs in your library you have never played."""
    data          = _load()
    played_paths  = set(data.get("tracks", {}).keys())
    never_played  = [
        t for t in library
        if t.path not in played_paths
    ]
    return never_played[:limit]


def generate_most_skipped(
    library: List[Track], limit: int = 20
) -> List[Track]:
    """Songs you tend to skip -- maybe time to remove them."""
    data   = _load()
    tracks = data.get("tracks", {})
    skipped = sorted(
        [(k, v) for k, v in tracks.items()
         if v.get("skip_count", 0) > 0],
        key=lambda x: x[1].get("skip_count", 0),
        reverse=True,
    )
    paths = [k for k, v in skipped[:limit]]
    return _tracks_from_paths(paths, library)


def generate_favorites(
    library: List[Track], limit: int = 25
) -> List[Track]:
    """
    Smart favorites -- tracks with high completion rate
    and multiple plays. These are songs you actually
    listen to all the way through repeatedly.
    """
    data   = _load()
    tracks = data.get("tracks", {})
    scored = []
    for path, info in tracks.items():
        plays       = info.get("play_count",  0)
        completions = info.get("completions", 0)
        total_time  = info.get("total_time",  0)
        if plays < 2:
            continue
        # Score = completions * plays + bonus for total time
        score = (completions * 2) + plays + (total_time / 300)
        scored.append((path, score))

    scored.sort(key=lambda x: x[1], reverse=True)
    paths = [p for p, s in scored[:limit]]
    return _tracks_from_paths(paths, library)


def generate_discovery(
    library: List[Track], limit: int = 25
) -> List[Track]:
    """
    Discovery mix -- blend of never played and
    lightly played tracks for fresh listening.
    """
    data         = _load()
    tracks_stats = data.get("tracks", {})
    lightly      = [
        t for t in library
        if tracks_stats.get(t.path, {}).get("play_count", 0) <= 2
    ]
    import random
    random.shuffle(lightly)
    return lightly[:limit]


def generate_top_rated(
    library: List[Track], min_stars: int = 4
) -> List[Track]:
    """Songs you rated 4 or 5 stars."""
    from core.ratings import get_by_rating
    paths = get_by_rating(min_stars, 5)
    return _tracks_from_paths(paths, library)


def generate_unrated(library: List[Track]) -> List[Track]:
    """Songs you have never rated."""
    from core.ratings import get_unrated
    paths = get_unrated([t.path for t in library])
    import random
    random.shuffle(paths)
    return _tracks_from_paths(paths[:30], library)


def save_all_smart_playlists(library: List[Track]):
    """
    Generates and saves all smart playlists to the
    playlists/ folder as .m3u files.
    Called automatically on launch and can be triggered
    manually from the library browser.
    """
    playlists = {
        "smart_top_played":      generate_top_played(library),
        "smart_recently_played": generate_recently_played(library),
        "smart_never_played":    generate_never_played(library),
        "smart_favorites":       generate_favorites(library),
        "smart_discovery":       generate_discovery(library),
        "smart_top_rated":       generate_top_rated(library),
        "smart_unrated":         generate_unrated(library),
    }
    saved = []
    for name, tracks in playlists.items():
        if not tracks:
            continue
        q = Queue()
        q.set_tracks(tracks)
        save_playlist(name, q)
        saved.append(f"{name} ({len(tracks)} tracks)")
        logger.info(f"Smart playlist saved: {name}")

    logger.info(f"Smart playlists generated: {len(saved)}")
    return saved
