"""Write error log entries without ever making a failing request fail worse."""

import logging
import re
import sys
import traceback

from django.db import connection

from apps.audit.context import current as request_context
from apps.tenants import rls

from .models import ErrorEvent, Source

log = logging.getLogger(__name__)

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
_SECRETISH = re.compile(
    r"(?i)\b(pass(word)?|secret|token|code|pin|authorization|key)\b(\s*[=:]\s*)\S+"
)
_LONG_TOKEN = re.compile(r"\b[A-Za-z0-9_\-]{32,}\b")


def scrub(text: str, limit: int) -> str:
    """Drop email addresses and secret-looking values (they can sit in database errors)."""
    text = _EMAIL.sub("[email]", text or "")
    text = _SECRETISH.sub(lambda m: f"{m.group(1)}{m.group(3)}[filtered]", text)
    text = _LONG_TOKEN.sub("[filtered]", text)
    return text[:limit]


def record(**fields) -> ErrorEvent | None:
    """Save one entry. Never raises: logging an error must not cause another."""
    if connection.in_atomic_block and connection.needs_rollback:
        return None
    for name, limit in (("message", 500), ("detail", 8000)):
        fields[name] = scrub(fields.get(name, ""), limit)
    fields["path"] = (fields.get("path") or "").split("?", 1)[0][:300]
    fields["error_type"] = (fields.get("error_type") or "Error")[:120]
    try:
        with rls.bypass():
            return ErrorEvent.objects.create(**fields)
    except Exception:  # noqa: BLE001
        log.warning("Could not write the error log entry", exc_info=True)
        return None


def _tenant_id(member) -> str | None:
    # DRF sets request.tenant on its own request wrapper, but the database session
    # carries the tenant the request was scoped to (apps/accounts/authentication.py).
    try:
        acting = rls._get(rls.TENANT_SETTING)
    except Exception:  # noqa: BLE001
        acting = ""
    if acting:
        return acting
    return getattr(member, "tenant_id", None)


def on_request_exception(sender, request=None, **kwargs):
    """Django signal: a view raised (the response will be a 500)."""
    exc_type, exc, tb = sys.exc_info()
    if exc is None or request is None:
        return
    user = getattr(request, "user", None)
    member = (
        user if getattr(user, "is_authenticated", False) and hasattr(user, "tenant_id") else None
    )
    record(
        tenant_id=_tenant_id(member),
        source=Source.SERVER,
        app="api",
        status_code=500,
        method=request.method or "",
        path=request.path,
        error_type=exc_type.__name__,
        message=str(exc),
        detail="".join(traceback.format_exception(exc_type, exc, tb))[-8000:],
        member=member,
        request_id=getattr(request, "request_id", "") or request_context().request_id,
        user_agent=request.META.get("HTTP_USER_AGENT", "")[:256],
    )
