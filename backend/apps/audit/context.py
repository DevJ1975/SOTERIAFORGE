"""Who and where a request came from, for audit entries and log lines.

`RequestContextMiddleware` sets these per request; `record()` and the JSON log
formatter read them. Outside a request (management commands, workers) they are empty.
"""

import re
import uuid
from contextvars import ContextVar
from dataclasses import dataclass

from django.conf import settings


@dataclass(frozen=True)
class RequestContext:
    request_id: str = ""
    ip: str | None = None
    user_agent: str = ""


_EMPTY = RequestContext()
_current: ContextVar[RequestContext | None] = ContextVar("forge_request_context", default=None)
_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{8,64}")


def current() -> RequestContext:
    return _current.get() or _EMPTY


def client_ip(request) -> str | None:
    """The caller's address, counting `NUM_PROXIES` trusted hops back in X-Forwarded-For
    (the same rule DRF throttles use), so a client-sent header can't spoof it."""
    proxies = settings.REST_FRAMEWORK.get("NUM_PROXIES") or 0
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if proxies and forwarded:
        hops = [h.strip() for h in forwarded.split(",") if h.strip()]
        if hops:
            return hops[-min(proxies, len(hops))]
    return request.META.get("REMOTE_ADDR") or None


class RequestContextMiddleware:
    """Tags each request with an id (echoed as X-Request-ID) and its source."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = request.META.get("HTTP_X_REQUEST_ID", "")
        request_id = incoming if _REQUEST_ID.fullmatch(incoming) else uuid.uuid4().hex
        context = RequestContext(
            request_id=request_id,
            ip=client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:256],
        )
        request.request_id = request_id
        token = _current.set(context)
        try:
            response = self.get_response(request)
        finally:
            _current.reset(token)
        response["X-Request-ID"] = request_id
        return response
