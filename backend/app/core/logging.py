"""Structured logging configuration.

Uses ``structlog`` when available and falls back to the standard library
logging module otherwise. Every subsystem obtains its logger via
:func:`get_logger`.
"""
from __future__ import annotations

import logging
import sys
from typing import Any

from app.config import settings

try:  # pragma: no cover - optional dependency
    import structlog

    _HAVE_STRUCTLOG = True
except Exception:  # pragma: no cover
    _HAVE_STRUCTLOG = False


_CONFIGURED = False


def configure_logging() -> None:
    """Configure root logging once, at import of the application."""
    global _CONFIGURED
    if _CONFIGURED:
        return

    level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    if _HAVE_STRUCTLOG and settings.LOG_JSON:
        structlog.configure(
            processors=[
                structlog.contextvars.merge_contextvars,
                structlog.processors.add_log_level,
                structlog.processors.TimeStamper(fmt="iso"),
                structlog.processors.StackInfoRenderer(),
                structlog.processors.format_exc_info,
                structlog.processors.JSONRenderer(),
            ],
            wrapper_class=structlog.make_filtering_bound_logger(level),
            logger_factory=structlog.PrintLoggerFactory(),
            cache_logger_on_first_use=True,
        )
    elif _HAVE_STRUCTLOG:
        structlog.configure(
            processors=[
                structlog.contextvars.merge_contextvars,
                structlog.processors.add_log_level,
                structlog.processors.TimeStamper(fmt="%H:%M:%S"),
                structlog.dev.ConsoleRenderer(colors=sys.stderr.isatty()),
            ],
            wrapper_class=structlog.make_filtering_bound_logger(level),
            logger_factory=structlog.PrintLoggerFactory(),
            cache_logger_on_first_use=True,
        )
    else:
        logging.basicConfig(
            level=level,
            format="%(asctime)s %(levelname)-7s %(name)s :: %(message)s",
            stream=sys.stdout,
        )

    _CONFIGURED = True


def get_logger(name: str) -> Any:
    """Return a logger for ``name`` (structlog BoundLogger or stdlib Logger)."""
    configure_logging()
    if _HAVE_STRUCTLOG:
        return structlog.get_logger(name)
    return logging.getLogger(name)
