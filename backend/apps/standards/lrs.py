"""A tenant's own Learning Record Store (LRS): checking it and sending statements to it.

The endpoint is typed in by a tenant admin and the server connects to it, so this is
written against server-side request forgery, like `apps.assets.importer`:

- https only, no credentials, query or fragment in the URL;
- every address the host resolves to must be public, and the connection is made to
  one of those checked addresses (no second DNS lookup to rebind), with TLS and the
  Host header still using the name;
- redirects are refused, timeouts are short and response bodies are never read.

Authentication is HTTP Basic with the key and secret the LRS issued (what SCORM Cloud,
Watershed, Veracity, Learning Locker and Yet Analytics all hand out).
"""

import base64
import ipaddress
import json
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx
from django.conf import settings

from apps.accounts.mfa import decrypt

XAPI_VERSION = "1.0.3"
TIMEOUT = httpx.Timeout(20.0, connect=5.0)
# Tests swap in an httpx.MockTransport here.
TRANSPORT: httpx.BaseTransport | None = None


# What the admin is told, by reason. Fixed text: nothing from an exception reaches a
# response (CodeQL py/stack-trace-exposure).
MESSAGES = {
    "invalid": "That isn't a valid web address.",
    "scheme": "The LRS address must start with https://.",
    "parts": (
        "Enter the address without a user name, password, ? or #. "
        "Put the key and secret in their own fields."
    ),
    "ip": "Use the LRS's host name, not an IP address.",
    "host": "Use the LRS's full public host name.",
    "dns": "The LRS host name couldn't be found. Check the address.",
    "private": "The LRS host isn't a public address, so Forge can't send to it.",
}


class Refused(ValueError):
    """The endpoint can't be used; `code` is a key of MESSAGES."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def describe(error: Refused) -> str:
    for code, message in MESSAGES.items():
        if code == error.code:
            return message
    return MESSAGES["invalid"]


@dataclass(frozen=True)
class Target:
    host: str
    port: int
    path: str  # the xAPI base path, without a trailing slash


def parse_endpoint(raw: str) -> Target:
    """The LRS's xAPI base URL, e.g. https://lrs.example.com/data/xAPI."""
    try:
        parts = urlsplit(raw.strip())
        port = parts.port
    except ValueError:
        raise Refused("invalid") from None
    host = (parts.hostname or "").lower().rstrip(".")
    if parts.scheme != "https" or not host:
        raise Refused("scheme")
    if parts.username or parts.password or parts.query or parts.fragment:
        raise Refused("parts")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise Refused("ip")
    if "." not in host:
        raise Refused("host")
    path = parts.path.rstrip("/")
    if path.endswith("/statements"):
        # People often paste the statements resource; the base is one level up.
        path = path[: -len("/statements")]
    return Target(host=host, port=port or 443, path=path)


def normalized(raw: str) -> str:
    target = parse_endpoint(raw)
    port = "" if target.port == 443 else f":{target.port}"
    return f"https://{target.host}{port}{target.path}"


def public_address(host: str, port: int) -> str:
    """One address for `host`, after checking that all of them are public."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        raise Refused("dns") from None
    addresses = [ipaddress.ip_address(info[4][0]) for info in infos]
    if not addresses or not all(a.is_global for a in addresses):
        raise Refused("private")
    return str(addresses[0])


def basic_auth(key: str, secret: str) -> str:
    return "Basic " + base64.b64encode(f"{key}:{secret}".encode()).decode()


def _request(target: Target, method: str, resource: str, auth: str, **kwargs) -> int:
    """Status code of one request to `{base}/{resource}`; the body is not read."""
    address = public_address(target.host, target.port)
    literal = f"[{address}]" if ":" in address else address
    host_header = target.host if target.port == 443 else f"{target.host}:{target.port}"
    headers = {
        "Host": host_header,
        "Authorization": auth,
        "X-Experience-API-Version": XAPI_VERSION,
        **kwargs.pop("headers", {}),
    }
    with (
        httpx.Client(
            timeout=TIMEOUT, follow_redirects=False, trust_env=False, transport=TRANSPORT
        ) as client,
        client.stream(
            method,
            f"https://{literal}:{target.port}{target.path}/{resource}",
            headers=headers,
            extensions={"sni_hostname": target.host},
            **kwargs,
        ) as response,
    ):
        return response.status_code


def check(endpoint: str, key: str, secret: str) -> tuple[bool, str]:
    """Ask the LRS for one statement with these credentials: proves the address,
    TLS and the key/secret without writing anything. (ok, message for the admin)."""
    try:
        target = parse_endpoint(endpoint)
        status = _request(
            target, "GET", "statements", basic_auth(key, secret), params={"limit": "1"}
        )
    except Refused as error:
        return False, describe(error)
    except httpx.HTTPError as error:
        return False, f"Couldn't reach the LRS ({type(error).__name__})."
    if status == 200:
        return True, "Connected. The LRS accepted the key and secret."
    if status in (401, 403):
        return False, f"The LRS refused the key and secret (HTTP {status})."
    if status == 404:
        return False, "The LRS answered 404. Check the address is its xAPI base URL."
    if 300 <= status < 400:
        return False, f"The LRS redirected (HTTP {status}). Enter the final address."
    return False, f"The LRS answered HTTP {status}."


def deliver(connection, statement) -> str:
    """PUT one outbox statement to the tenant's LRS. "" when stored, else the error
    to record on the row (kept short and free of secrets)."""
    try:
        target = parse_endpoint(connection.endpoint)
        status = _request(
            target,
            "PUT",
            "statements",
            basic_auth(connection.key, decrypt(connection.secret)),
            params={"statementId": str(statement.pk)},
            headers={"Content-Type": "application/json"},
            content=json.dumps(statement.payload, allow_nan=False).encode(),
        )
    except Refused as error:
        return f"LRS refused: {describe(error)}"[:200]
    except httpx.HTTPError as error:
        return f"LRS transport: {type(error).__name__}"
    except Exception as error:  # e.g. a secret written under a key that was rotated away
        return f"LRS setup: {type(error).__name__}"
    # Only 204 is stored. A resend of an identical statement also gets 204; a 409 means
    # the LRS holds a different statement under this id, which needs a person to look.
    return "" if status == 204 else f"LRS HTTP {status}"


def platform_configured() -> bool:
    url = urlsplit(settings.XAPI_LRS_ENDPOINT)
    return bool(
        url.scheme == "https"
        and url.netloc
        and not (url.username or url.password or url.query or url.fragment)
        and settings.XAPI_LRS_AUTH
    )
