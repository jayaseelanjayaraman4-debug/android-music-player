"""Centralized logging with automatic log rotation."""
import logging
import os

LOG_DIR  = os.path.expanduser("~/termux-music-player/data")
LOG_FILE = os.path.join(LOG_DIR, "player.log")
os.makedirs(LOG_DIR, exist_ok=True)

logger = logging.getLogger("termux_player")

if not logger.handlers:
    logger.setLevel(logging.DEBUG)

    # Rotating file handler -- max 2MB, keeps 2 backups
    from logging.handlers import RotatingFileHandler
    handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes  = 2 * 1024 * 1024,
        backupCount = 2,
        encoding  = "utf-8",
    )
    handler.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    ))
    logger.addHandler(handler)
