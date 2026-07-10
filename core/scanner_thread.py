"""
Runs scan_library on a daemon thread and delivers results back via a
callback, so a large /sdcard scan never freezes playback or the UI.
"""
import threading
from typing import Callable, List, Optional

from core.library import Track, scan_library
from utils.logger import logger


class AsyncLibraryScanner:
    def __init__(self):
        self._thread: Optional[threading.Thread] = None
        self.scanning: bool = False

    def scan(self, root_dir: str, on_complete: Callable[[List[Track]], None],
              on_progress: Optional[Callable[[int, int], None]] = None,
              use_cache: bool = True):
        if self.scanning:
            logger.warning("Scan already in progress, ignoring duplicate request.")
            return

        def _worker():
            self.scanning = True
            try:
                tracks = scan_library(root_dir, use_cache=use_cache, progress_callback=on_progress)
                on_complete(tracks)
            except Exception as e:
                logger.error(f"Async scan failed: {e}")
                on_complete([])
            finally:
                self.scanning = False

        self._thread = threading.Thread(target=_worker, daemon=True)
        self._thread.start()
