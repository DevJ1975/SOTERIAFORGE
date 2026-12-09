"""Apple Push Notification service, token-based (a .p8 key), over HTTP/2.

Set APNS_KEY_ID, APNS_TEAM_ID and APNS_KEY (the .p8 file's text, PEM) to switch it on.
Without them nothing is sent and messages are marked skipped.
"""

import time
from dataclasses import dataclass

import httpx
import jwt
from django.conf import settings

HOSTS = {
    "production": "https://api.push.apple.com",
    "sandbox": "https://api.sandbox.push.apple.com",
}
# Apple wants a provider token refreshed at most every 20 minutes and at least hourly.
TOKEN_TTL = 40 * 60

_token: tuple[str, float] | None = None


def enabled() -> bool:
    return bool(settings.APNS_KEY_ID and settings.APNS_TEAM_ID and settings.APNS_KEY)


def provider_token(now: float | None = None) -> str:
    global _token
    now = time.time() if now is None else now
    if _token is None or now - _token[1] > TOKEN_TTL:
        signed = jwt.encode(
            {"iss": settings.APNS_TEAM_ID, "iat": int(now)},
            settings.APNS_KEY,
            algorithm="ES256",
            headers={"kid": settings.APNS_KEY_ID},
        )
        _token = (signed, now)
    return _token[0]


@dataclass
class Result:
    ok: bool
    # The token is dead (uninstalled, or signed in elsewhere): stop sending to it.
    gone: bool = False
    # Worth trying again later (Apple or the network had trouble).
    retry: bool = False
    reason: str = ""


def payload(title: str, body: str, link: str) -> dict:
    out: dict = {"aps": {"alert": {"title": title, "body": body}, "sound": "default"}}
    if link:
        out["link"] = link
    return out


def send(client: httpx.Client, *, token: str, environment: str, topic: str, body: dict) -> Result:
    try:
        res = client.post(
            f"{HOSTS[environment]}/3/device/{token}",
            json=body,
            headers={
                "authorization": f"bearer {provider_token()}",
                "apns-topic": topic,
                "apns-push-type": "alert",
                "apns-priority": "10",
            },
            timeout=10,
        )
    except httpx.HTTPError as exc:
        return Result(ok=False, retry=True, reason=type(exc).__name__)
    if res.status_code == 200:
        return Result(ok=True)
    try:
        reason = str(res.json().get("reason", ""))[:100]
    except ValueError:
        reason = ""
    if res.status_code == 410 or reason in {
        "BadDeviceToken",
        "Unregistered",
        "DeviceTokenNotForTopic",
    }:
        return Result(ok=False, gone=True, reason=reason or "Unregistered")
    return Result(ok=False, retry=res.status_code >= 429, reason=reason or str(res.status_code))


def client() -> httpx.Client:
    return httpx.Client(http2=True)
