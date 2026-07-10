"""
Offline song statistics.
Tracks play count, last played, total listening time,
skip count, and completion rate per track.
All stored in data/stats.json — no internet needed.
"""
import json
import os
import time
from typing import Dict, List
from utils.logger import logger

STATS_PATH = os.path.expanduser(
    "~/termux-music-player/data/stats.json"
)


def _load() -> dict:
    try:
        if os.path.isfile(STATS_PATH):
            with open(STATS_PATH) as f:
                return json.load(f)
    except Exception:
        pass
    return {"tracks": {}, "sessions": [], "total_time": 0}


def _save(data: dict):
    try:
        os.makedirs(os.path.dirname(STATS_PATH), exist_ok=True)
        tmp = STATS_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, STATS_PATH)
    except Exception as e:
        logger.warning(f"Stats save failed: {e}")


def record_play(track_path: str, title: str,
                artist: str, duration: float):
    """Call when a track starts playing."""
    data  = _load()
    key   = track_path
    now   = time.time()
    tracks = data.setdefault("tracks", {})

    if key not in tracks:
        tracks[key] = {
            "title":        title,
            "artist":       artist,
            "play_count":   0,
            "skip_count":   0,
            "total_time":   0.0,
            "last_played":  None,
            "first_played": now,
            "completions":  0,
        }

    tracks[key]["play_count"]  += 1
    tracks[key]["last_played"]  = now
    tracks[key]["title"]        = title
    tracks[key]["artist"]       = artist

    data["total_time"] = data.get("total_time", 0) + 0
    _save(data)


def record_completion(track_path: str,
                      listened_seconds: float,
                      total_seconds: float):
    """Call when track ends or user skips."""
    data   = _load()
    key    = track_path
    tracks = data.setdefault("tracks", {})

    if key in tracks:
        tracks[key]["total_time"] = (
            tracks[key].get("total_time", 0) + listened_seconds
        )
        completion_rate = (
            listened_seconds / total_seconds
            if total_seconds > 0 else 0
        )
        if completion_rate >= 0.80:
            tracks[key]["completions"] = (
                tracks[key].get("completions", 0) + 1
            )
        elif completion_rate < 0.25:
            tracks[key]["skip_count"] = (
                tracks[key].get("skip_count", 0) + 1
            )

    data["total_time"] = (
        data.get("total_time", 0) + listened_seconds
    )
    _save(data)


def get_top_tracks(limit: int = 20) -> List[dict]:
    """Returns most played tracks."""
    data   = _load()
    tracks = data.get("tracks", {})
    sorted_tracks = sorted(
        [{"path": k, **v} for k, v in tracks.items()],
        key=lambda x: x.get("play_count", 0),
        reverse=True,
    )
    return sorted_tracks[:limit]


def get_recent_tracks(limit: int = 20) -> List[dict]:
    """Returns recently played tracks."""
    data   = _load()
    tracks = data.get("tracks", {})
    sorted_tracks = sorted(
        [{"path": k, **v} for k, v in tracks.items()
         if v.get("last_played")],
        key=lambda x: x.get("last_played", 0),
        reverse=True,
    )
    return sorted_tracks[:limit]


def get_total_listening_time() -> float:
    """Returns total seconds listened across all sessions."""
    return _load().get("total_time", 0.0)


def get_track_stats(track_path: str) -> dict:
    """Returns stats for a single track."""
    data = _load()
    return data.get("tracks", {}).get(track_path, {})


def format_duration(seconds: float) -> str:
    seconds = int(seconds)
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    if h > 0:
        return f"{h}h {m}m"
    return f"{m}m {s}s"


def get_summary() -> dict:
    """Returns overall listening summary."""
    data      = _load()
    tracks    = data.get("tracks", {})
    total     = data.get("total_time", 0)
    top       = get_top_tracks(1)
    recent    = get_recent_tracks(1)

    return {
        "total_tracks_played": len(tracks),
        "total_listening_time": format_duration(total),
        "total_seconds": total,
        "top_track": top[0] if top else None,
        "last_played": recent[0] if recent else None,
        "most_played_artist": _top_artist(tracks),
    }


def _top_artist(tracks: dict) -> str:
    artist_counts: Dict[str, int] = {}
    for info in tracks.values():
        artist = info.get("artist", "Unknown")
        artist_counts[artist] = (
            artist_counts.get(artist, 0) +
            info.get("play_count", 0)
        )
    if not artist_counts:
        return "None"
    return max(artist_counts, key=artist_counts.get)
