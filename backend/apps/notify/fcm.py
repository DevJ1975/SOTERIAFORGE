"""Firebase Cloud Messaging (HTTP v1), for the Forge Immersive Android app.

Delivery only: Firebase is the pipe Google gives Android apps for notifications, and
nothing else of Firebase is used (no analytics, no Crashlytics). Set FCM_SERVICE_ACCOUNT
to the JSON key of a Firebase service account with the "Firebase Cloud Messaging API
Admin" role to switch it on; without it Android devices are skipped like Apple ones are
without an APNs key. How to make the key: docs/android-push.md.

The send is one HTTPS POST per device. Google wants an OAuth access token, which we get
by signing a short JWT with the service account's private key and trading it at
Google's token endpoint; the token is good for an hour and is reused until near then.
"""

import json
import time
from dataclasses import dataclass
from functools import lru_cache

import httpx
import jwt
from django.conf import settings

from .apns import Result

SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 (a URL, not a secret)
SEND_URL = "https://fcm.googleapis.com/v1/projects/{project}/messages:send"
# The app makes this channel at start-up (ForgeMessagingService.kt); Android files
# a notification under it, and the learner can turn it off on its own in Settings.
CHANNEL = "forge"


@dataclass(frozen=True)
class Account:
    project_id: str
    client_email: str
    private_key: str
    token_uri: str


_access: tuple[str, float] | None = None


@lru_cache(maxsize=4)
def _parse(raw: str) -> Account | None:
    try:
        data = json.loads(raw)
        return Account(
            project_id=data["project_id"],
            client_email=data["client_email"],
            private_key=data["private_key"],
            token_uri=data.get("token_uri") or TOKEN_URL,
        )
    except (ValueError, KeyError, TypeError):
        return None


def account() -> Account | None:
    raw = settings.FCM_SERVICE_ACCOUNT
    return _parse(raw) if raw else None


def enabled() -> bool:
    return account() is not None


def access_token(http: httpx.Client, now: float | None = None) -> str:
    """A Google OAuth token for sending, fetched once an hour (with five minutes spare)."""
    global _access
    now = time.time() if now is None else now
    if _access is not None and now < _access[1]:
        return _access[0]
    acct = account()
    if acct is None:
        raise RuntimeError("FCM_SERVICE_ACCOUNT is not set")
    assertion = jwt.encode(
        {
            "iss": acct.client_email,
            "scope": SCOPE,
            "aud": acct.token_uri,
            "iat": int(now),
            "exp": int(now) + 3600,
        },
        acct.private_key,
        algorithm="RS256",
    )
    res = http.post(
        acct.token_uri,
        data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion},
        timeout=10,
    )
    res.raise_for_status()
    body = res.json()
    _access = (body["access_token"], now + int(body.get("expires_in", 3600)) - 300)
    return _access[0]


def payload(token: str, title: str, body: str, link: str) -> dict:
    """A notification message: Android shows it itself when the app isn't open, and a
    tap opens the app with `link` in the launch intent's extras (MainActivity reads it).
    `link` goes in `data` too, because a message that arrives while the app is open is
    handed to the app instead, which shows it the same way."""
    message: dict = {
        "token": token,
        "notification": {"title": title, "body": body},
        "android": {"priority": "high", "notification": {"channel_id": CHANNEL}},
    }
    if link:
        message["data"] = {"link": link}
    return {"message": message}


# FCM's answers that mean "this token will never work again": the app was removed,
# the token was replaced, or it belongs to another Firebase project.
GONE = {"UNREGISTERED", "SENDER_ID_MISMATCH"}


def send(http: httpx.Client, *, token: str, body: dict) -> Result:
    acct = account()
    if acct is None:
        return Result(ok=False, reason="FCM is not configured")
    try:
        res = http.post(
            SEND_URL.format(project=acct.project_id),
            json=body,
            headers={"authorization": f"Bearer {access_token(http)}"},
            timeout=10,
        )
    except httpx.HTTPError as exc:
        return Result(ok=False, retry=True, reason=type(exc).__name__)
    if res.status_code == 200:
        return Result(ok=True)
    code = ""
    try:
        error = res.json().get("error", {})
        code = str(error.get("status", ""))
        for detail in error.get("details", []):
            code = str(detail.get("errorCode") or code)
    except (ValueError, AttributeError):
        pass
    if res.status_code == 404 or code in GONE:
        return Result(ok=False, gone=True, reason=code or "UNREGISTERED")
    return Result(
        ok=False,
        retry=res.status_code == 429 or res.status_code >= 500,
        reason=code or str(res.status_code),
    )
