"""Structured logging configuration for the application."""
from __future__ import annotations

import io
import logging
import sys


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger with a consistent format.

    Uses UTF-8 stream wrapper on Windows to avoid UnicodeEncodeError
    when log messages contain non-ASCII characters (arrows, etc.).
    """
    fmt = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    date_fmt = "%Y-%m-%d %H:%M:%S"

    # Wrap stdout with a UTF-8 TextIOWrapper to avoid CP1252 issues on Windows
    try:
        stdout_utf8 = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True)
    except AttributeError:
        # sys.stdout may not have .buffer in some environments (e.g. redirected)
        stdout_utf8 = sys.stdout

    handler = logging.StreamHandler(stdout_utf8)
    handler.setFormatter(logging.Formatter(fmt=fmt, datefmt=date_fmt))

    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    root.handlers.clear()
    root.addHandler(handler)

    # Silence noisy third-party loggers
    for noisy in ("httpx", "httpcore", "urllib3", "faiss", "sentence_transformers"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
