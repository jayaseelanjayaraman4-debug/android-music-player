"""
Sleep timer — pauses playback after a set number of minutes.
Runs on its own daemon thread so it never blocks the UI.
"""
import threading
import time
from utils.logger import logger


class SleepTimer:
    def __init__(self):
        self._thread:    threading.Thread = None
        self._cancelled: bool             = False
        self.active:     bool             = False
        self.remaining:  float            = 0.0   # seconds left

    def start(self, minutes: int, on_expire):
        """Start countdown. on_expire() is called when time runs out."""
        self.cancel()
        if minutes <= 0:
            return

        self._cancelled = False
        self.active     = True
        self.remaining  = float(minutes * 60)

        def _worker():
            while self.remaining > 0 and not self._cancelled:
                time.sleep(1)
                self.remaining = max(0, self.remaining - 1)
            if not self._cancelled:
                self.active = False
                logger.info("Sleep timer expired — pausing playback.")
                try:
                    on_expire()
                except Exception as e:
                    logger.warning(f"Sleep timer callback error: {e}")

        self._thread = threading.Thread(target=_worker, daemon=True)
        self._thread.start()
        logger.info(f"Sleep timer started: {minutes} minutes.")

    def cancel(self):
        self._cancelled = True
        self.active     = False
        self.remaining  = 0.0
        logger.info("Sleep timer cancelled.")

    def remaining_str(self) -> str:
        """Returns e.g. '12:34' for display in the TUI."""
        secs = int(self.remaining)
        return f"{secs // 60}:{secs % 60:02d}"
