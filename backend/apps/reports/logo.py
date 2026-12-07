"""The tenant's logo, fetched for report exports without opening a request-forgery hole.

`branding.logoUrl` is any https URL a tenant admin typed, so it is fetched like the
media importer fetches (apps/assets/importer.py):

- https on the default port, no credentials in the URL;
- every address the host resolves to must be public, and the connection goes to one of
  those checked addresses (no second lookup to rebind);
- no redirects, a short timeout, and a small size cap;
- the bytes must decode as a raster image of sane size, and are re-encoded as PNG, so
  nothing but pixels reaches the PDF or the deck.

Any failure means "no logo": the report still renders. Results (including misses) are
cached for an hour so a burst of exports does not refetch.
"""

import hashlib
import io
import ipaddress
import logging
import socket
from urllib.parse import urlsplit

import httpx
from django.core.cache import cache

log = logging.getLogger(__name__)

TIMEOUT = httpx.Timeout(5.0, connect=3.0)
MAX_BYTES = 2 * 1024 * 1024
MAX_PIXELS = 25_000_000
MAX_SIDE = 600
CACHE_SECONDS = 3600
MISS = b""


class LogoRefused(Exception):
    pass


def _target(url: str) -> tuple[str, str]:
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise LogoRefused("not a URL") from None
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or not host or parts.username or parts.password:
        raise LogoRefused("https without credentials only")
    if port not in (None, 443):
        raise LogoRefused("default port only")
    target = parts.path or "/"
    if parts.query:
        target += f"?{parts.query}"
    return host, target


def _public_address(host: str) -> str:
    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError:
        raise LogoRefused("unresolvable") from None
    addresses = [ipaddress.ip_address(info[4][0]) for info in infos]
    if not addresses or not all(a.is_global for a in addresses):
        raise LogoRefused("not a public address")
    return str(addresses[0])


def _download(host: str, address: str, target: str) -> bytes:
    literal = f"[{address}]" if ":" in address else address
    with (
        httpx.Client(timeout=TIMEOUT, follow_redirects=False, trust_env=False) as client,
        client.stream(
            "GET",
            f"https://{literal}{target}",
            headers={"Host": host, "Accept": "image/png,image/jpeg,image/gif,image/*"},
            extensions={"sni_hostname": host},
        ) as response,
    ):
        if response.status_code != 200:
            raise LogoRefused(f"HTTP {response.status_code}")
        declared = response.headers.get("content-length", "")
        if declared.isdigit() and int(declared) > MAX_BYTES:
            raise LogoRefused("too large")
        body = bytearray()
        for chunk in response.iter_bytes(64 * 1024):
            body += chunk
            if len(body) > MAX_BYTES:
                raise LogoRefused("too large")
        return bytes(body)


def _as_png(raw: bytes) -> bytes:
    from PIL import Image

    try:
        image = Image.open(io.BytesIO(raw))
        if image.format not in {"PNG", "JPEG", "GIF", "WEBP"}:
            raise LogoRefused(f"unsupported image type {image.format}")
        width, height = image.size
        if width * height > MAX_PIXELS:
            raise LogoRefused("too many pixels")
        image.load()
    except LogoRefused:
        raise
    except Exception:  # noqa: BLE001 - any decode failure is just "not an image"
        raise LogoRefused("not an image") from None
    image = image.convert("RGBA")
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def fetch_png(url: str) -> bytes | None:
    """PNG bytes of the logo at `url`, or None when there is none or it can't be used."""
    if not url:
        return None
    key = "report-logo:" + hashlib.sha256(url.encode()).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return cached or None
    try:
        host, target = _target(url)
        png = _as_png(_download(host, _public_address(host), target))
    except (LogoRefused, httpx.HTTPError) as error:
        log.info("Report logo skipped: %s", type(error).__name__ if not str(error) else error)
        png = MISS
    cache.set(key, png, CACHE_SECONDS)
    return png or None


def for_tenant(tenant) -> bytes | None:
    return fetch_png(((tenant.branding or {}).get("logoUrl") or "").strip())
