"""Logging helpers shared by Django's LOGGING and uvicorn's --log-config.

Railway (like most log collectors) marks everything on stderr as an error, so
informational lines go to stdout and only warnings and errors go to stderr.
"""

import logging


class BelowWarning(logging.Filter):
    """Pass only DEBUG and INFO records."""

    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno < logging.WARNING


def split_handlers(formatter: str | None = None) -> dict:
    """A stdout handler for info and below, and a stderr handler for warnings and up."""
    extra = {"formatter": formatter} if formatter else {}
    return {
        "stdout": {
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout",
            "filters": ["below_warning"],
            **extra,
        },
        "stderr": {
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stderr",
            "level": "WARNING",
            **extra,
        },
    }
