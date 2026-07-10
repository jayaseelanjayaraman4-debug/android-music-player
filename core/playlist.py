"""Queue management: ordering, shuffle, repeat, and .m3u import/export."""
import os
import random
from enum import Enum
from typing import List, Optional

from core.library import Track, extract_metadata
from utils.logger import logger


class RepeatMode(Enum):
    OFF = "off"
    ONE = "one"
    ALL = "all"


class Queue:
    def __init__(self):
        self._tracks: List[Track] = []
        self._order: List[int] = []   # indices into _tracks, possibly shuffled
        self._position: int = -1
        self.shuffle_enabled: bool = False
        self.repeat_mode: RepeatMode = RepeatMode.OFF

    # ---------- building the queue ----------

    def set_tracks(self, tracks: List[Track]):
        self._tracks = list(tracks)
        self._rebuild_order()
        self._position = 0 if self._tracks else -1

    def add_track(self, track: Track):
        self._tracks.append(track)
        self._rebuild_order(keep_position=True)

    def clear(self):
        self._tracks = []
        self._order = []
        self._position = -1

    def _rebuild_order(self, keep_position: bool = False):
        current_track = self.current_track() if keep_position else None
        indices = list(range(len(self._tracks)))
        if self.shuffle_enabled:
            random.shuffle(indices)
        self._order = indices
        if current_track is not None and current_track in self._tracks:
            self._position = self._order.index(self._tracks.index(current_track))
        elif self._order:
            self._position = 0
        else:
            self._position = -1

    # ---------- shuffle / repeat ----------

    def toggle_shuffle(self):
        self.shuffle_enabled = not self.shuffle_enabled
        self._rebuild_order(keep_position=True)
        logger.info(f"Shuffle {'on' if self.shuffle_enabled else 'off'}")

    def cycle_repeat(self):
        order = [RepeatMode.OFF, RepeatMode.ALL, RepeatMode.ONE]
        idx = order.index(self.repeat_mode)
        self.repeat_mode = order[(idx + 1) % len(order)]
        logger.info(f"Repeat mode: {self.repeat_mode.value}")

    # ---------- navigation ----------

    def current_track(self) -> Optional[Track]:
        if not self._order or self._position < 0:
            return None
        real_index = self._order[self._position]
        return self._tracks[real_index]

    def next_track(self) -> Optional[Track]:
        if not self._order:
            return None

        if self.repeat_mode == RepeatMode.ONE:
            return self.current_track()

        if self._position + 1 < len(self._order):
            self._position += 1
        elif self.repeat_mode == RepeatMode.ALL:
            self._position = 0
        else:
            return None  # end of queue, nothing to play

        return self.current_track()

    def previous_track(self) -> Optional[Track]:
        if not self._order:
            return None
        if self._position - 1 >= 0:
            self._position -= 1
        elif self.repeat_mode == RepeatMode.ALL:
            self._position = len(self._order) - 1
        return self.current_track()

    def has_next(self) -> bool:
        if self.repeat_mode in (RepeatMode.ONE, RepeatMode.ALL):
            return bool(self._order)
        return self._position + 1 < len(self._order)

    # ---------- .m3u import/export ----------

    def export_m3u(self, filepath: str):
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write("#EXTM3U\n")
                for track in self._tracks:
                    f.write(f"#EXTINF:{int(track.duration)},{track.artist} - {track.title}\n")
                    f.write(f"{track.path}\n")
            logger.info(f"Playlist exported to {filepath}")
        except Exception as e:
            logger.error(f"Failed to export playlist {filepath}: {e}")
            raise

    @classmethod
    def from_m3u(cls, filepath: str) -> "Queue":
        q = cls()
        tracks: List[Track] = []
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if os.path.isfile(line):
                        tracks.append(extract_metadata(line))
                    else:
                        logger.warning(f"Playlist entry missing on disk, skipped: {line}")
        except Exception as e:
            logger.error(f"Failed to load playlist {filepath}: {e}")
        q.set_tracks(tracks)
        return q




# ---------------- smart queue ops (Phase 4) ----------------

    def play_next(self, track: Track):
        """Inserts track immediately after the currently playing one."""
        self._tracks.append(track)
        new_real_index = len(self._tracks) - 1
        insert_at = self._position + 1
        self._order.insert(insert_at, new_real_index)
        logger.info(f"Queued next: {track.title}")

    def add_to_queue(self, track: Track):
        """Appends track to the end of the play order."""
        self._tracks.append(track)
        self._order.append(len(self._tracks) - 1)
        if self._position < 0:
            self._position = 0
        logger.info(f"Added to queue: {track.title}")

    def add_many_to_queue(self, tracks: List[Track]):
        for t in tracks:
            self.add_to_queue(t)

    def remove_at_queue_index(self, queue_index: int):
        """Removes an item from the *visible order*, not the raw track list."""
        if 0 <= queue_index < len(self._order):
            del self._order[queue_index]
            if self._position >= len(self._order):
                self._position = len(self._order) - 1

    def move_in_queue(self, from_index: int, to_index: int):
        if 0 <= from_index < len(self._order) and 0 <= to_index < len(self._order):
            item = self._order.pop(from_index)
            self._order.insert(to_index, item)

    def get_upcoming(self, limit: int = 50) -> List[Track]:
        """Tracks from current position onward, in play order -- for the Queue TUI panel."""
        if self._position < 0:
            return []
        upcoming_indices = self._order[self._position: self._position + limit]
        return [self._tracks[i] for i in upcoming_indices]

    def get_queue_snapshot(self) -> List[Track]:
        """Full play order (for the queue management view), independent of shuffle internals."""
        return [self._tracks[i] for i in self._order]
