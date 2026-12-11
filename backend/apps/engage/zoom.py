"""Zoom as the Forge Engage video provider (ENGAGE_VIDEO_PROVIDER=zoom).

Two Zoom apps, both on the account that hosts the classes (docs/zoom-setup.md):

* a Server-to-Server OAuth app creates a meeting when a session starts, ends it when
  the session ends, and fetches the host's ZAK so the instructor joins as host;
* a General app with the Meeting SDK signs the short-lived JWT the browser joins with.

Secrets, access tokens, ZAKs and passcodes are never logged.
"""

import logging
import secrets
import string
import threading
import time
from urllib.parse import quote

import httpx
import jwt
from django.conf import settings
from rest_framework.exceptions import APIException

logger = logging.getLogger(__name__)

API = "https://api.zoom.us/v2"
OAUTH_URL = "https://zoom.us/oauth/token"
TIMEOUT = httpx.Timeout(5.0, connect=3.0)
# A join signature lives this long; Zoom requires exp - iat of at least 30 minutes.
SIGNATURE_TTL = 2 * 3600
# Issued a little in the past so a server clock slightly ahead of Zoom's is accepted.
SIGNATURE_SKEW = 30
# A cached access token is refreshed this long before Zoom says it expires.
TOKEN_MARGIN = 60

# Tests swap in an httpx.MockTransport; production uses the default transport.
_transport: httpx.BaseTransport | None = None
_token_lock = threading.Lock()
_token: tuple[str, float] | None = None  # (access token, monotonic expiry)


class ZoomUnavailable(APIException):
    status_code = 503
    default_detail = "Zoom classrooms are unavailable right now. Please try again in a moment."


class ZoomHostsBusy(APIException):
    status_code = 409
    default_detail = (
        "Every Zoom host is already running a class. End another class first, "
        "or ask your administrator to add another Zoom host user."
    )


def host_users() -> list[str]:
    """The Zoom users (emails or ids) who host class meetings, from ZOOM_HOST_USER.

    Zoom lets a user host one meeting at a time, so each host user runs one class at a
    time; list several, comma separated, to run several classes at once.
    """
    hosts: list[str] = []
    for part in str(settings.ZOOM_HOST_USER or "").split(","):
        host = part.strip()
        if host and host.lower() not in {h.lower() for h in hosts}:
            hosts.append(host)
    return hosts or ["me"]


def pick_host(busy) -> str:
    """The first host user not already hosting a live class; ZoomHostsBusy when none is."""
    taken = {str(h).strip().lower() for h in busy if h}
    for host in host_users():
        if host.lower() not in taken:
            return host
    raise ZoomHostsBusy()


def enabled() -> bool:
    return settings.ENGAGE_VIDEO_PROVIDER == "zoom"


def check_configuration() -> None:
    missing = [
        name
        for name in (
            "ZOOM_ACCOUNT_ID",
            "ZOOM_S2S_CLIENT_ID",
            "ZOOM_S2S_CLIENT_SECRET",
            "ZOOM_SDK_CLIENT_ID",
            "ZOOM_SDK_CLIENT_SECRET",
        )
        if not getattr(settings, name)
    ]
    if missing:
        # Names only: never the values.
        logger.error("Engage Zoom configuration is incomplete: %s", ", ".join(missing))
        raise ZoomUnavailable()


def _client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT, transport=_transport)


def reset_token_cache() -> None:
    global _token
    with _token_lock:
        _token = None


def access_token() -> str:
    """A Server-to-Server OAuth access token, cached until shortly before it expires."""
    global _token
    check_configuration()
    with _token_lock:
        if _token and _token[1] > time.monotonic():
            return _token[0]
        try:
            with _client() as client:
                reply = client.post(
                    OAUTH_URL,
                    params={
                        "grant_type": "account_credentials",
                        "account_id": settings.ZOOM_ACCOUNT_ID,
                    },
                    auth=(settings.ZOOM_S2S_CLIENT_ID, settings.ZOOM_S2S_CLIENT_SECRET),
                )
            reply.raise_for_status()
            body = reply.json()
            token = body["access_token"]
            lifetime = int(body.get("expires_in", 3600))
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            logger.warning("Zoom OAuth token request failed: %s", _describe(error))
            raise ZoomUnavailable() from None
        _token = (token, time.monotonic() + max(0, lifetime - TOKEN_MARGIN))
        return token


def _describe(error: Exception) -> str:
    """Enough to debug without leaking: the status code or the error type, never bodies."""
    if isinstance(error, httpx.HTTPStatusError):
        return f"HTTP {error.response.status_code}"
    return type(error).__name__


def _call(method: str, path: str, *, retry: bool = True, **kwargs) -> httpx.Response:
    token = access_token()
    try:
        with _client() as client:
            reply = client.request(
                method, f"{API}{path}", headers={"Authorization": f"Bearer {token}"}, **kwargs
            )
    except httpx.HTTPError as error:
        logger.warning("Zoom API %s %s failed: %s", method, path.split("?")[0], _describe(error))
        raise ZoomUnavailable() from None
    if reply.status_code == 401 and retry:
        # The cached token was revoked or rotated early: fetch a fresh one once.
        reset_token_cache()
        return _call(method, path, retry=False, **kwargs)
    return reply


def _passcode() -> str:
    """Ten characters with at least one letter and one digit (Zoom's limit is 10)."""
    alphabet = string.ascii_letters + string.digits
    while True:
        code = "".join(secrets.choice(alphabet) for _ in range(10))
        if any(c.isdigit() for c in code) and any(c.isalpha() for c in code):
            return code


def create_meeting(topic: str, host: str | None = None) -> dict:
    """Create the class meeting for `host` (default: the first host user).

    Returns the number, passcode, join URL and the host it was made for.
    """
    host = host or host_users()[0]
    reply = _call(
        "POST",
        f"/users/{quote(host, safe='@')}/meetings",
        json={
            "topic": topic[:200] or "Forge Engage class",
            "type": 2,
            "duration": 120,
            "password": _passcode(),
            "default_password": False,
            "settings": {
                "waiting_room": True,
                "join_before_host": False,
                "mute_upon_entry": True,
                "host_video": True,
                "participant_video": False,
                "approval_type": 2,  # no registration
                # Learners join with their Forge name, not a Zoom account.
                "meeting_authentication": False,
                "auto_recording": "none",
            },
        },
    )
    if reply.status_code != 201:
        logger.warning("Zoom meeting creation failed: HTTP %s", reply.status_code)
        raise ZoomUnavailable()
    try:
        body = reply.json()
        return {
            "number": str(body["id"]),
            "passcode": str(body.get("password") or ""),
            "join_url": str(body.get("join_url") or ""),
            "host": host,
        }
    except (ValueError, KeyError, TypeError):
        logger.warning("Zoom meeting creation returned an unexpected body")
        raise ZoomUnavailable() from None


def end_meeting(number: str) -> None:
    """End the meeting for everyone. A meeting that is already over or gone is fine."""
    reply = _call("PUT", f"/meetings/{number}/status", json={"action": "end"})
    if reply.status_code in {200, 204, 404}:
        return
    if reply.status_code == 400:
        # Zoom answers 400 (code 3000-range) when the meeting is not in progress.
        return
    logger.warning("Zoom meeting end failed: HTTP %s", reply.status_code)
    raise ZoomUnavailable()


def host_zak(host: str | None = None) -> str:
    """The host's ZAK: lets the instructor's browser start the meeting as its host."""
    host = host or host_users()[0]
    reply = _call("GET", f"/users/{quote(host, safe='@')}/token", params={"type": "zak"})
    if reply.status_code != 200:
        logger.warning("Zoom ZAK request failed: HTTP %s", reply.status_code)
        raise ZoomUnavailable()
    try:
        token = reply.json()["token"]
    except (ValueError, KeyError, TypeError):
        token = None
    if not isinstance(token, str) or not token:
        logger.warning("Zoom ZAK response had no token")
        raise ZoomUnavailable()
    return token


def signature(number: str, role: int, *, now: float | None = None) -> str:
    """The Meeting SDK join JWT (https://developers.zoom.us/docs/meeting-sdk/auth/)."""
    check_configuration()
    if role not in (0, 1):
        raise ValueError("role must be 0 (participant) or 1 (host)")
    iat = int(now if now is not None else time.time()) - SIGNATURE_SKEW
    exp = iat + SIGNATURE_TTL
    payload = {
        "appKey": settings.ZOOM_SDK_CLIENT_ID,
        "sdkKey": settings.ZOOM_SDK_CLIENT_ID,
        "mn": str(number),
        "role": role,
        "iat": iat,
        "exp": exp,
        "tokenExp": exp,
    }
    return jwt.encode(payload, settings.ZOOM_SDK_CLIENT_SECRET, algorithm="HS256")
