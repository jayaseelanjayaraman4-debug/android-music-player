"""
BPM (Beats Per Minute) detector.
Analyzes audio samples using onset detection and
autocorrelation to find the tempo of each track.
Runs on a background thread, displays in now-playing.
Works completely offline using numpy only.
"""
import threading
import time
from typing import Optional
import numpy as np
from utils.logger import logger


class BpmDetector:
    def __init__(self):
        self._lock        = threading.RLock()
        self._current_bpm: Optional[float] = None
        self._current_path: Optional[str]  = None
        self._thread:       Optional[threading.Thread] = None
        self.on_bpm_detected: Optional[callable] = None

    def detect(self, path: str, samples: np.ndarray,
               sample_rate: int):
        """
        Starts async BPM detection for a track.
        Calls on_bpm_detected(bpm) when done.
        """
        with self._lock:
            self._current_path = path
            self._current_bpm  = None

        self._thread = threading.Thread(
            target=self._detect_worker,
            args=(path, samples, sample_rate),
            daemon=True
        )
        self._thread.start()

    def _detect_worker(self, path: str,
                        samples: np.ndarray,
                        sample_rate: int):
        try:
            bpm = self._analyze(samples, sample_rate)
            with self._lock:
                if self._current_path == path:
                    self._current_bpm = bpm
            logger.debug(
                f"BPM detected: {bpm:.1f} "
                f"[{path.split('/')[-1]}]"
            )
            if self.on_bpm_detected and bpm > 0:
                self.on_bpm_detected(bpm)
        except Exception as e:
            logger.debug(f"BPM detection failed: {e}")

    def _analyze(self, samples: np.ndarray,
                 sr: int) -> float:
        """
        BPM detection using energy-based onset detection
        + autocorrelation on the onset strength envelope.

        Steps:
        1. Downsample to 8kHz for speed
        2. Split into short frames
        3. Calculate energy per frame (onset envelope)
        4. Autocorrelate the envelope to find periodicity
        5. Find the peak lag = beat period = BPM
        """
        # Work on a 30-second window from middle of track
        target_sr   = 8000
        max_samples = target_sr * 30

        # Downsample
        ratio      = sr // target_sr
        if ratio > 1:
            downsampled = samples[::ratio]
        else:
            downsampled = samples

        # Take 30s from middle
        mid   = len(downsampled) // 2
        start = max(0, mid - max_samples // 2)
        audio = downsampled[start:start + max_samples]

        if len(audio) < target_sr * 5:
            return 0.0

        # Frame-based energy envelope
        frame_size = target_sr // 10   # 100ms frames
        hop_size   = frame_size // 2

        energies = []
        for i in range(0, len(audio) - frame_size, hop_size):
            frame  = audio[i:i + frame_size]
            energy = float(np.sum(frame ** 2))
            energies.append(energy)

        if len(energies) < 20:
            return 0.0

        envelope = np.array(energies)

        # Normalize
        env_max = envelope.max()
        if env_max > 0:
            envelope = envelope / env_max

        # Onset strength = positive differences only
        onset = np.diff(envelope)
        onset = np.maximum(onset, 0)

        # Autocorrelation to find beat period
        # BPM range: 60-200 BPM
        # At 100ms per frame: 60 BPM = 10 frames,
        #                     200 BPM = 3 frames
        min_lag = int(60 / 200 * 10)   # 3 frames at 200 BPM
        max_lag = int(60 / 60  * 10)   # 10 frames at 60 BPM

        if len(onset) < max_lag * 2:
            return 0.0

        # Compute autocorrelation for range of lags
        corr = np.correlate(onset, onset, mode="full")
        corr = corr[len(corr)//2:]

        # Find best lag in BPM range
        if max_lag >= len(corr):
            max_lag = len(corr) - 1

        search_range = corr[min_lag:max_lag]
        if len(search_range) == 0:
            return 0.0

        best_lag = np.argmax(search_range) + min_lag

        # Convert lag to BPM
        # frames_per_second = 1000ms / 100ms = 10
        frames_per_second = 1000 / (frame_size / target_sr * 1000)
        bpm = (frames_per_second / best_lag) * 60.0

        # Sanity check
        if bpm < 50 or bpm > 250:
            return 0.0

        # Round to nearest 0.5
        return round(bpm * 2) / 2

    def get_bpm(self) -> Optional[float]:
        with self._lock:
            return self._current_bpm

    @staticmethod
    def bpm_label(bpm: Optional[float]) -> str:
        if bpm is None or bpm <= 0:
            return ""
        b = int(bpm)
        if b < 70:
            mood = "slow"
        elif b < 100:
            mood = "relaxed"
        elif b < 120:
            mood = "moderate"
        elif b < 140:
            mood = "energetic"
        elif b < 160:
            mood = "fast"
        else:
            mood = "intense"
        return f"{b} BPM · {mood}"
