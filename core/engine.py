"""
Core playback engine with gapless crossfade, ReplayGain,
Dynamic EQ, and statistics tracking.
Optimized for Vivo Y75 4G + OnePlus Buds Nord 4 Pro.
"""
import copy
import os
import threading
import time
from typing import Callable, Optional

import mpv

from core.library import Track
from core.playlist import Queue
from core.crossfade import CrossfadeEngine
from core.dynamic_eq import DynamicEQAnalyzer
from core.replaygain import read_replaygain, calculate_mpv_volume
from core.stats import record_play, record_completion
from core.vocal_remover import VocalProcessor
from core.bpm import BpmDetector
from core.ratings import cycle_rating, get_rating, rating_display
from utils.logger import logger


class PlaybackError(Exception):
    pass


class AudioEngine:

    def __init__(self, queue: Optional[Queue] = None):
        self.queue: Queue      = queue or Queue()
        self._volume: int      = 80
        self._lock             = threading.RLock()
        self._shut_down        = False
        self._intentional_stop = False
        self._loading          = False
        self._had_position     = False
        self._current_track:   Optional[Track] = None
        self._track_start_pos: float = 0.0

        self.on_track_change: Optional[Callable[[Track], None]] = None
        self.on_error:        Optional[Callable[[str],   None]] = None
        self.on_track_end:    Optional[Callable[[],      None]] = None

        # Vocal processor
        self._vocal = VocalProcessor()

        # BPM detector
        self._bpm = BpmDetector()

        # Dynamic EQ -- init BEFORE _apply_dynamic_gains is referenced
        self._dynamic_eq = DynamicEQAnalyzer()
        self._dynamic_eq.on_gains_update = self._apply_dynamic_gains
        self._dynamic_eq.start()

        # Crossfade settings
        self.crossfade_enabled:  bool  = True
        self.crossfade_duration: float = 3.0

        # Primary mpv instance
        self._player   = self._make_player()

        # Secondary mpv instance for crossfade
        self._player_b = self._make_player()

        # Which player is currently active
        self._active_player = self._player

        # Crossfade engine
        self._crossfader = CrossfadeEngine(
            fade_duration=self.crossfade_duration
        )

        # EOF watcher thread
        threading.Thread(
            target=self._watcher, daemon=True
        ).start()

        logger.info("AudioEngine initialized.")

    # ── MPV factory ──────────────────────────────────────────────────────

    def _make_player(self):
        try:
            player = mpv.MPV(
                video=False,
                ytdl=False,
                input_default_bindings=False,
                input_vo_keyboard=False,
            )
            player.volume = self._volume
            return player
        except Exception as e:
            logger.critical(f"Failed to create mpv instance: {e}")
            raise PlaybackError(f"Audio backend failed: {e}")

    # ── EOF watcher ───────────────────────────────────────────────────────

    def _watcher(self):
        preload_triggered = False
        while not self._shut_down:
            time.sleep(0.3)
            try:
                if self._intentional_stop or self._loading:
                    self._had_position = False
                    preload_triggered  = False
                    continue

                pos = None
                dur = None
                try:
                    pos = self._active_player.time_pos
                    dur = self._active_player.duration
                except Exception:
                    pass

                if pos is not None and pos > 0:
                    self._had_position = True

                    # Trigger crossfade near end of track
                    if (
                        dur and
                        self.crossfade_enabled and
                        not preload_triggered and
                        not self._crossfader.is_active and
                        dur - pos <= self.crossfade_duration + 1.0
                    ):
                        preload_triggered = True
                        threading.Thread(
                            target=self._trigger_crossfade,
                            daemon=True
                        ).start()

                elif pos is None and self._had_position:
                    self._had_position = False
                    preload_triggered  = False

                    # Record completion stats
                    if self._current_track:
                        try:
                            listened = (
                                self.get_position() or 0.0
                            )
                            total = getattr(
                                self._current_track,
                                "duration", 0.0
                            )
                            record_completion(
                                self._current_track.path,
                                listened, total
                            )
                        except Exception:
                            pass

                    if (
                        not self._intentional_stop and
                        not self._loading and
                        not self._crossfader.is_active
                    ):
                        logger.info("Track ended, advancing.")
                        threading.Thread(
                            target=self._advance,
                            daemon=True
                        ).start()

            except Exception as e:
                logger.debug(f"Watcher error: {e}")

    # ── Crossfade ─────────────────────────────────────────────────────────

    def _trigger_crossfade(self):
        if not self.queue.has_next():
            return
        next_track = self._peek_next()
        if not next_track or not os.path.isfile(next_track.path):
            return

        logger.info(f"Crossfade → {next_track.title}")

        next_player = (
            self._player_b
            if self._active_player is self._player
            else self._player
        )

        def on_fade_complete():
            advanced = self.queue.next_track()
            self._active_player = next_player
            self._had_position  = False
            if advanced:
                self._current_track = advanced
                if self.on_track_change:
                    self.on_track_change(advanced)

        self._crossfader.start_crossfade(
            current_player = self._active_player,
            next_player    = next_player,
            next_path      = next_track.path,
            on_complete    = on_fade_complete,
        )

    def _peek_next(self) -> Optional[Track]:
        pos = self.queue._position
        if pos + 1 < len(self.queue._order):
            real_idx = self.queue._order[pos + 1]
            tracks   = self.queue._tracks
            if 0 <= real_idx < len(tracks):
                return tracks[real_idx]
        return None

    def _advance(self):
        time.sleep(0.3)
        if self._intentional_stop or self._loading or self._shut_down:
            return
        if self.on_track_end:
            try:
                self.on_track_end()
            except Exception:
                pass
        if self.queue.has_next():
            nxt = self.queue.next_track()
            if nxt:
                self.load_track(nxt)
        else:
            logger.info("End of queue.")

    # ── Dynamic EQ ────────────────────────────────────────────────────────

    def _apply_dynamic_gains(self, gains):
        """
        Called by DynamicEQAnalyzer with auto-computed gains.
        Blends them on top of the user's manual EQ settings.
        """
        if not self._dynamic_eq.enabled:
            return
        try:
            from core.dsp import build_filter_chain
            blended = copy.deepcopy(self.dsp_state)
            for i in range(min(10, len(gains))):
                blended.bands[i] = (
                    self.dsp_state.bands[i] + gains[i]
                )
            chain = build_filter_chain(blended)
            for player in (self._player, self._player_b):
                try:
                    player.af = chain
                except Exception:
                    pass
        except Exception as e:
            logger.debug(f"Dynamic gain apply error: {e}")

    def toggle_dynamic_eq(self) -> bool:
        self._dynamic_eq.enabled = not self._dynamic_eq.enabled
        if not self._dynamic_eq.enabled:
            self._apply_dsp_chain()
        logger.info(
            f"Dynamic EQ: "
            f"{'ON' if self._dynamic_eq.enabled else 'off'}"
        )
        return self._dynamic_eq.enabled

    def set_dynamic_eq_sensitivity(self, value: float):
        self._dynamic_eq.sensitivity = max(0.5, min(2.0, value))

    def get_genre_hint(self) -> str:
        return self._dynamic_eq.analyze_genre_hint()

    # ── Helpers ───────────────────────────────────────────────────────────

    def _emit_error(self, msg: str):
        logger.error(msg)
        if self.on_error:
            try:
                self.on_error(msg)
            except Exception:
                pass

    def _wait_for_start(self, timeout: float = 8.0):
        start = time.time()
        while time.time() - start < timeout:
            try:
                if self._active_player.time_pos is not None:
                    return
            except Exception:
                pass
            time.sleep(0.1)
        logger.debug("Playback start timeout (non-fatal).")

    # ── Public controls ───────────────────────────────────────────────────

    def load_track(self, track: Track) -> bool:
        if not os.path.isfile(track.path):
            self._emit_error(f"File not found: {track.path}")
            return False
        if not os.access(track.path, os.R_OK):
            self._emit_error(f"Cannot read: {track.path}")
            return False

        with self._lock:
            try:
                self._loading          = True
                self._intentional_stop = True
                self._had_position     = False
                self._current_track    = track

                # Stop both players
                for p in (self._player, self._player_b):
                    try:
                        p.stop()
                    except Exception:
                        pass

                # Reset to primary player
                self._active_player        = self._player
                self._active_player.volume = self._volume
                self._active_player.play(track.path)

                self._wait_for_start()
                self._intentional_stop = False
                self._loading          = False

                # Apply ReplayGain
                try:
                    gain, peak = read_replaygain(track.path)
                    rg_vol     = calculate_mpv_volume(
                        self._volume, gain, peak
                    )
                    self._active_player.volume = rg_vol
                    if gain is not None:
                        logger.debug(
                            f"ReplayGain {gain:+.1f}dB "
                            f"vol {self._volume}→{rg_vol}"
                        )
                except Exception as e:
                    logger.debug(f"ReplayGain error: {e}")

                # Record play in stats
                try:
                    record_play(
                        track.path, track.title,
                        track.artist,
                        getattr(track, "duration", 0)
                    )
                except Exception:
                    pass

                if self.on_track_change:
                    self.on_track_change(track)

                logger.info(f"Now playing: {track.title}")
                return True

            except Exception as e:
                self._intentional_stop = False
                self._loading          = False
                self._emit_error(
                    f"Failed to play '{track.filename}': {e}"
                )
                return False

    def play(self):
        with self._lock:
            try:
                self._active_player.pause = False
            except Exception as e:
                self._emit_error(f"Resume failed: {e}")

    def pause(self):
        with self._lock:
            try:
                self._active_player.pause = True
            except Exception as e:
                self._emit_error(f"Pause failed: {e}")

    def toggle_pause(self):
        with self._lock:
            try:
                self._active_player.pause = \
                    not self._active_player.pause
            except Exception as e:
                self._emit_error(f"Toggle failed: {e}")

    def stop(self):
        with self._lock:
            try:
                self._intentional_stop = True
                self._had_position     = False
                self._player.stop()
                self._player_b.stop()
            except Exception as e:
                self._emit_error(f"Stop failed: {e}")

    def next(self) -> bool:
        with self._lock:
            self._intentional_stop = True
            self._had_position     = False
        track = self.queue.next_track()
        if track is None:
            return False
        return self.load_track(track)

    def previous(self) -> bool:
        with self._lock:
            self._intentional_stop = True
            self._had_position     = False
        track = self.queue.previous_track()
        if track is None:
            return False
        return self.load_track(track)

    def seek(self, seconds: float, relative: bool = True):
        with self._lock:
            try:
                self._active_player.seek(
                    seconds,
                    reference="relative" if relative else "absolute"
                )
            except Exception as e:
                self._emit_error(f"Seek failed: {e}")

    def toggle_crossfade(self) -> bool:
        self.crossfade_enabled = not self.crossfade_enabled
        return self.crossfade_enabled

    def set_crossfade_duration(self, seconds: float):
        self.crossfade_duration          = max(1.0, min(8.0, seconds))
        self._crossfader.fade_duration   = self.crossfade_duration

    # ── Volume ────────────────────────────────────────────────────────────

    def set_volume(self, level: int):
        level = max(0, min(100, level))
        with self._lock:
            try:
                self._active_player.volume = level
                self._volume               = level
            except Exception as e:
                self._emit_error(f"Volume error: {e}")

    def volume_up(self,   step: int = 5):
        self.set_volume(self._volume + step)

    def volume_down(self, step: int = 5):
        self.set_volume(self._volume - step)

    def get_volume(self) -> int:
        return self._volume

    # ── DSP ───────────────────────────────────────────────────────────────

    @property
    def dsp_state(self):
        if not hasattr(self, "_dsp_state"):
            from core.dsp import DspState
            self._dsp_state = DspState()
        return self._dsp_state

    @dsp_state.setter
    def dsp_state(self, value):
        self._dsp_state = value

    def _apply_dsp_chain(self):
        from core.dsp import build_filter_chain
        with self._lock:
            chain = build_filter_chain(
                self.dsp_state,
                self._vocal.get_filter()
            )
            for player in (self._player, self._player_b):
                try:
                    player.af = chain
                except Exception as e:
                    logger.error(f"DSP error: {e}")
                    try:
                        player.af = ""
                    except Exception:
                        pass

    def set_eq_preset(self, name: str):
        from core.dsp import apply_preset
        self.dsp_state = apply_preset(self.dsp_state, name)
        self._apply_dsp_chain()

    def set_eq_band(self, index: int, gain: float):
        from core.dsp import set_band
        self.dsp_state = set_band(self.dsp_state, index, gain)
        self._apply_dsp_chain()

    def set_bass_boost(self, gain: float):
        from core.dsp import MAX_BASS_GAIN
        self.dsp_state.bass_boost = max(
            -6.0, min(MAX_BASS_GAIN, gain)
        )
        self._apply_dsp_chain()

    def toggle_spatial(self):
        self.dsp_state.spatial_enabled = \
            not self.dsp_state.spatial_enabled
        self._apply_dsp_chain()

    def cycle_rating(self) -> int:
        track = self._current_track
        if not track:
            return 0
        return cycle_rating(track.path)

    def get_current_rating(self) -> int:
        track = self._current_track
        if not track:
            return 0
        return get_rating(track.path)

    def get_current_bpm(self):
        return self._bpm.get_bpm()

    def cycle_vocal_mode(self) -> str:
        mode = self._vocal.cycle_mode()
        self._apply_dsp_chain()
        return mode

    def cycle_spatial_mode(self) -> str:
        from core.dsp import SPATIAL_MODES
        modes   = list(SPATIAL_MODES.keys())
        current = self.dsp_state.spatial_mode
        idx     = modes.index(current) if current in modes else 0
        nxt     = modes[(idx + 1) % len(modes)]
        self.dsp_state.spatial_mode    = nxt
        self.dsp_state.spatial_enabled = nxt != "off"
        self._apply_dsp_chain()
        return nxt

    def toggle_normalize(self):
        self.dsp_state.normalize_enabled = \
            not self.dsp_state.normalize_enabled
        self._apply_dsp_chain()

    def toggle_fatigue_protection(self) -> bool:
        self.dsp_state.fatigue_protection = \
            not self.dsp_state.fatigue_protection
        self._apply_dsp_chain()
        return self.dsp_state.fatigue_protection

    def toggle_loudness_contour(self) -> bool:
        self.dsp_state.loudness_contour = \
            not self.dsp_state.loudness_contour
        self._apply_dsp_chain()
        return self.dsp_state.loudness_contour

    def toggle_presence_boost(self) -> bool:
        self.dsp_state.presence_boost = \
            not self.dsp_state.presence_boost
        self._apply_dsp_chain()
        return self.dsp_state.presence_boost

    def toggle_long_listen(self) -> bool:
        self.dsp_state.long_listen_mode = \
            not self.dsp_state.long_listen_mode
        self._apply_dsp_chain()
        return self.dsp_state.long_listen_mode

    def set_hardware_profile(self, profile: str):
        from core.dsp import HARDWARE_PROFILES
        if profile in HARDWARE_PROFILES:
            self.dsp_state.hardware_profile = profile
            self._apply_dsp_chain()

    # ── Status ────────────────────────────────────────────────────────────

    def get_position(self) -> float:
        try:
            return self._active_player.time_pos or 0.0
        except Exception:
            return 0.0

    def get_duration(self) -> float:
        try:
            return self._active_player.duration or 0.0
        except Exception:
            return 0.0

    def is_paused(self) -> bool:
        try:
            return bool(self._active_player.pause)
        except Exception:
            return True

    # ── Shutdown ──────────────────────────────────────────────────────────

    def shutdown(self):
        if self._shut_down:
            return
        self._shut_down = True
        try:
            self._dynamic_eq.stop()
        except Exception:
            pass
        with self._lock:
            for player in (self._player, self._player_b):
                try:
                    player.terminate()
                except Exception as e:
                    logger.warning(f"mpv shutdown error: {e}")
        logger.info("AudioEngine shutdown complete.")
