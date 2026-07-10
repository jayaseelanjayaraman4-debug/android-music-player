"""
Gapless crossfade engine.
Uses two mpv instances alternating between tracks.
Instance A plays current song.
Instance B preloads and starts next song.
They overlap during crossfade window.
"""
import threading
import time
from typing import Callable, Optional
from utils.logger import logger


class CrossfadeEngine:
    def __init__(self, fade_duration: float = 3.0):
        """
        fade_duration: overlap time in seconds between tracks.
        3 seconds works best for Nord 4 Pro Bluetooth latency.
        """
        self.fade_duration    = fade_duration
        self._lock            = threading.RLock()
        self._active          = False
        self._fade_thread:    Optional[threading.Thread] = None
        self.on_fade_complete: Optional[Callable] = None

    def start_crossfade(self, current_player, next_player,
                        next_path: str,
                        on_complete: Callable):
        """
        Begins crossfade between current_player (fading out)
        and next_player (fading in).
        Runs entirely on a daemon thread.
        """
        if self._active:
            logger.debug("Crossfade already in progress, skipping.")
            return

        self._active = True

        def _fade_worker():
            try:
                steps    = 30
                interval = self.fade_duration / steps

                # Start next track at volume 0
                try:
                    next_player.volume = 0
                    next_player.play(next_path)
                    # Wait for next player to actually start
                    for _ in range(50):
                        if next_player.time_pos is not None:
                            break
                        time.sleep(0.1)
                except Exception as e:
                    logger.warning(f"Crossfade next player start: {e}")
                    self._active = False
                    return

                # Get starting volumes
                try:
                    start_vol = current_player.volume or 80
                except Exception:
                    start_vol = 80

                # Crossfade loop
                for step in range(steps + 1):
                    ratio = step / steps
                    try:
                        # Current fades out
                        current_player.volume = int(
                            start_vol * (1.0 - ratio)
                        )
                        # Next fades in
                        next_player.volume = int(
                            start_vol * ratio
                        )
                    except Exception:
                        break
                    time.sleep(interval)

                # Stop the old player cleanly
                try:
                    current_player.stop()
                    current_player.volume = start_vol
                except Exception:
                    pass

                # Restore next player to full volume
                try:
                    next_player.volume = start_vol
                except Exception:
                    pass

                logger.info("Crossfade complete.")
                if on_complete:
                    on_complete()

            except Exception as e:
                logger.error(f"Crossfade error: {e}")
            finally:
                self._active = False

        self._fade_thread = threading.Thread(
            target=_fade_worker, daemon=True
        )
        self._fade_thread.start()

    @property
    def is_active(self) -> bool:
        return self._active
