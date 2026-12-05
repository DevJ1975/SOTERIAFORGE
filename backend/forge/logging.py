"""Structured (JSON) log lines for the platform's log drain (SOC 2 CC7.2).

Each line carries the request id from apps/audit/context.py, so an audit entry, an
error in Sentry and the request's log lines can be tied together.
"""

import json
import logging
from datetime import UTC, datetime

from apps.audit.context import current

# Attributes every LogRecord has; anything else was passed with `extra=` and is kept.
_STANDARD = set(vars(logging.makeLogRecord({}))) | {"message", "asctime"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        context = current()
        line = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if context.request_id:
            line["request_id"] = context.request_id
        if record.exc_info:
            line["exc"] = self.formatException(record.exc_info)
        for key, value in vars(record).items():
            if key not in _STANDARD and not key.startswith("_"):
                line[key] = value
        return json.dumps(line, default=str)
