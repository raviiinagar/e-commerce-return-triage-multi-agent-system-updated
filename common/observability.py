"""Small, privacy-safe structured logging helpers for local and Cloud Run use."""

from __future__ import annotations

import json
import logging
import os
import sys
from typing import Any

_ROOT_LOGGER_NAME = "return_triage"


def configure_logging() -> None:
    """Send this application's JSON log events to stdout exactly once.

    Cloud Run automatically ingests stdout. Keeping a dedicated logger prevents
    us from changing Streamlit's own logging configuration.
    """
    logger = logging.getLogger(_ROOT_LOGGER_NAME)
    if logger.handlers:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    logger.setLevel(getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO))
    logger.propagate = False


def get_logger(name: str) -> logging.Logger:
    configure_logging()
    return logging.getLogger(f"{_ROOT_LOGGER_NAME}.{name}")


def log_event(event: str, *, logger: logging.Logger, level: int = logging.INFO, **fields: Any) -> None:
    """Write one Cloud Logging-compatible JSON event without request contents."""
    payload = {"severity": logging.getLevelName(level), "event": event, **fields}
    logger.log(level, json.dumps(payload, default=str, sort_keys=True))


def log_exception(event: str, *, logger: logging.Logger, error: Exception, **fields: Any) -> None:
    """Record a structured error event and preserve the traceback in stderr."""
    payload = {
        "severity": "ERROR",
        "event": event,
        "error_type": type(error).__name__,
        **fields,
    }
    logger.exception(json.dumps(payload, default=str, sort_keys=True))
