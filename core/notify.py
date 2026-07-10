"""
Android notification via termux-api.
Silently skipped if termux-api not installed.
"""
import shutil
import subprocess
import threading
from utils.logger import logger

_AVAILABLE = shutil.which("termux-notification") is not None


def notify_track_change(title: str, artist: str):
    if not _AVAILABLE:
        return

    def _worker():
        try:
            subprocess.run(
                [
                    "termux-notification",
                    "--id",      "termux_music_now_playing",
                    "--title",   title  or "Unknown Title",
                    "--content", artist or "Unknown Artist",
                    "--icon",    "ic_media_play",
                    "--priority","low",
                ],
                timeout=5,
                capture_output=True,
            )
        except Exception as e:
            logger.debug(f"Notification failed: {e}")

    threading.Thread(target=_worker, daemon=True).start()
