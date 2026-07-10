"""
Reads .lrc (synced lyrics) or .txt (plain lyrics) files that sit
alongside the audio file. No internet needed.

.lrc format example:
    [00:12.34] Some lyric line here
    [00:15.00] Next line
"""
import os
import re
from typing import List, Optional, Tuple

# (timestamp_in_seconds, lyric_text)
LrcLine = Tuple[float, str]


def _parse_lrc(filepath: str) -> List[LrcLine]:
    lines: List[LrcLine] = []
    pattern = re.compile(r"\[(\d+):(\d+\.\d+)\](.*)")
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            for raw in f:
                m = pattern.match(raw.strip())
                if m:
                    minutes  = int(m.group(1))
                    seconds  = float(m.group(2))
                    text     = m.group(3).strip()
                    timestamp = minutes * 60 + seconds
                    lines.append((timestamp, text))
    except Exception:
        pass
    return sorted(lines, key=lambda x: x[0])


def _parse_txt(filepath: str) -> List[LrcLine]:
    """Plain text lyrics — no timestamps, shown line by line."""
    lines: List[LrcLine] = []
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            for i, raw in enumerate(f):
                text = raw.strip()
                if text:
                    lines.append((float(i), text))
    except Exception:
        pass
    return lines


def load_lyrics(audio_path: str) -> Tuple[bool, List[LrcLine]]:
    """
    Returns (is_synced, lines).
    is_synced=True  -> timestamps are real seconds, use get_current_line()
    is_synced=False -> timestamps are just line indices
    """
    base = os.path.splitext(audio_path)[0]

    lrc_path = base + ".lrc"
    if os.path.isfile(lrc_path):
        lines = _parse_lrc(lrc_path)
        if lines:
            return True, lines

    txt_path = base + ".txt"
    if os.path.isfile(txt_path):
        return False, _parse_txt(txt_path)

    return False, []


def get_current_line(
    lines: List[LrcLine],
    position: float,
    context: int = 2
) -> Tuple[int, List[str]]:
    """
    Returns (current_index, visible_lines).
    visible_lines contains `context` lines before and after the
    current line so the display shows a rolling window.
    """
    if not lines:
        return 0, []

    current_idx = 0
    for i, (ts, _) in enumerate(lines):
        if ts <= position:
            current_idx = i

    lo = max(0, current_idx - context)
    hi = min(len(lines), current_idx + context + 1)

    visible = []
    for i in range(lo, hi):
        ts, text = lines[i]
        if i == current_idx:
            visible.append(f"[bold yellow]▶ {text}[/]")
        else:
            visible.append(f"[dim]  {text}[/]")

    return current_idx, visible
