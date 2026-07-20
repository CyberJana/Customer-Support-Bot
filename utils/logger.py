"""
utils/logger.py — Centralized logging configuration using Loguru.

All application modules should call get_logger(__name__) to obtain
a named logger backed by Loguru.
"""

import logging
import os
import sys
from typing import Optional

from loguru import logger

from config import settings

# ─── Ensure log directory exists ──────────────────────────────────────────────
os.makedirs(os.path.dirname(settings.LOG_FILE), exist_ok=True)

# Remove Loguru's default stderr sink
logger.remove()

# ─── Pretty console sink ──────────────────────────────────────────────────────
logger.add(
    sys.stdout,
    level=settings.LOG_LEVEL,
    format=(
        "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{line}</cyan> — "
        "<level>{message}</level>"
    ),
    colorize=True,
    backtrace=True,
    diagnose=settings.DEBUG,
)

# ─── Rotating file sink ───────────────────────────────────────────────────────
logger.add(
    settings.LOG_FILE,
    level=settings.LOG_LEVEL,
    rotation=f"{settings.LOG_MAX_BYTES} B",
    retention=settings.LOG_BACKUP_COUNT,
    compression="zip",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{line} — {message}",
    enqueue=True,         # Thread-safe async write
    backtrace=True,
    diagnose=False,       # Don't expose internals in log files
)


class InterceptHandler(logging.Handler):
    """Redirect standard-library logging to Loguru."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            level = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno  # type: ignore[assignment]

        frame, depth = logging.currentframe(), 2
        while frame and frame.f_code.co_filename == logging.__file__:
            frame = frame.f_back  # type: ignore[assignment]
            depth += 1

        logger.opt(depth=depth, exception=record.exc_info).log(level, record.getMessage())


def setup_logging() -> None:
    """Patch stdlib loggers (uvicorn, sqlalchemy, etc.) to route through Loguru."""
    logging.basicConfig(handlers=[InterceptHandler()], level=0, force=True)
    for name in ("uvicorn", "uvicorn.access", "uvicorn.error", "sqlalchemy.engine"):
        logging.getLogger(name).handlers = [InterceptHandler()]


def get_logger(name: Optional[str] = None):
    """Return a Loguru logger bound to a module name."""
    return logger.bind(name=name or "app")
