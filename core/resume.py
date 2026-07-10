import json
import os

RESUME_PATH = os.path.expanduser(
    "~/termux-music-player/data/resume.json"
)


def save_resume(track_index: int, position: float):
    try:
        os.makedirs(os.path.dirname(RESUME_PATH), exist_ok=True)
        with open(RESUME_PATH, "w") as f:
            json.dump({
                "track_index": track_index,
                "position":    round(position, 1)
            }, f)
    except Exception:
        pass


def load_resume() -> dict:
    try:
        if os.path.isfile(RESUME_PATH):
            with open(RESUME_PATH) as f:
                return json.load(f)
    except Exception:
        pass
    return {"track_index": 0, "position": 0.0}


def clear_resume():
    try:
        if os.path.isfile(RESUME_PATH):
            os.remove(RESUME_PATH)
    except Exception:
        pass
