"""
Song rating system.
Stores 1-5 star ratings per track in data/ratings.json.
Integrates with smart playlists to generate
"Top Rated" and "Unrated" playlists automatically.
"""
import json
import os
from typing import Dict, List, Optional
from utils.logger import logger

RATINGS_PATH = os.path.expanduser(
    "~/termux-music-player/data/ratings.json"
)

STARS = ["", "★", "★★", "★★★", "★★★★", "★★★★★"]
STAR_LABELS = [
    "",
    "Poor",
    "Fair",
    "Good",
    "Great",
    "Perfect",
]


def _load() -> Dict[str, int]:
    try:
        if os.path.isfile(RATINGS_PATH):
            with open(RATINGS_PATH) as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def _save(data: Dict[str, int]):
    try:
        os.makedirs(os.path.dirname(RATINGS_PATH), exist_ok=True)
        tmp = RATINGS_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, RATINGS_PATH)
    except Exception as e:
        logger.warning(f"Ratings save failed: {e}")


def rate_track(path: str, stars: int) -> bool:
    """
    Rate a track 1-5 stars.
    Pass 0 to remove rating.
    Returns True on success.
    """
    if stars < 0 or stars > 5:
        return False
    data = _load()
    if stars == 0:
        data.pop(path, None)
    else:
        data[path] = stars
    _save(data)
    logger.info(
        f"Rated {stars} stars: {os.path.basename(path)}"
    )
    return True


def get_rating(path: str) -> int:
    """Returns 0-5 star rating for track. 0 = unrated."""
    return _load().get(path, 0)


def get_all_ratings() -> Dict[str, int]:
    return _load()


def get_by_rating(
    min_stars: int = 1,
    max_stars: int = 5
) -> List[str]:
    """Returns list of paths with rating in given range."""
    data = _load()
    return [
        path for path, stars in data.items()
        if min_stars <= stars <= max_stars
        and os.path.isfile(path)
    ]


def get_unrated(library_paths: List[str]) -> List[str]:
    """Returns paths from library that have no rating."""
    rated = set(_load().keys())
    return [p for p in library_paths if p not in rated]


def rating_display(path: str) -> str:
    """Returns star display string for a track."""
    stars = get_rating(path)
    if stars == 0:
        return "[dim]☆☆☆☆☆[/]"
    rated   = "[yellow]" + STARS[stars] + "[/]"
    unrated = "[dim]" + "☆" * (5 - stars) + "[/]"
    return rated + unrated


def cycle_rating(path: str) -> int:
    """
    Cycles rating 0→1→2→3→4→5→0.
    Returns new rating.
    Good for single-key rating from now-playing screen.
    """
    current = get_rating(path)
    new_rating = (current + 1) % 6
    rate_track(path, new_rating)
    return new_rating
