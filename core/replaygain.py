"""
ReplayGain - reads tags only, does NOT adjust volume.
Volume adjustment disabled to prevent per-track
volume reset issues on Android mpv builds.
"""
from typing import Optional, Tuple
from utils.logger import logger


def read_replaygain(
    filepath: str
) -> Tuple[Optional[float], Optional[float]]:
    """Returns (None, None) -- tag reading disabled."""
    return None, None


def calculate_mpv_volume(
    base_volume:      int,
    gain_db:          Optional[float],
    peak:             Optional[float]  = None,
    preamp_db:        float            = 0.0,
    prevent_clipping: bool             = True,
) -> int:
    """Always returns base_volume unchanged."""
    return base_volume
