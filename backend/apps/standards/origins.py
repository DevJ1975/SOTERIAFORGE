"""Which app origins may embed and talk to SCORM / cmi5 content.

STANDARDS_APP_ORIGINS is the fixed list (local dev, extra hosts). On top of that every
tenant's own learner and admin sites (https://<tenant>.<root>, https://<tenant>.<admin
root>) count for that tenant's launches, so a new customer's lessons work without a
settings change (STANDARDS_TENANT_ORIGINS, on by default). The content origin and the
platform hosts that never run our apps are never app origins.

The iPhone/iPad app is the odd one out: it hosts the SCORM player inside a WKWebView page
it serves itself under STANDARDS_NATIVE_ORIGIN (a made-up https origin that is never
fetched over the network), so that origin is always allowed, for every tenant.
"""

from urllib.parse import urlsplit

from django.conf import settings


def _content_origin() -> str:
    url = urlsplit(settings.STANDARDS_CONTENT_ORIGIN)
    return f"{url.scheme}://{url.netloc}" if url.scheme and url.netloc else ""


def app_origins(tenant_id: str | None = None) -> list[str]:
    origins = list(settings.STANDARDS_APP_ORIGINS)
    native = settings.STANDARDS_NATIVE_ORIGIN
    if native and native not in origins:
        origins.append(native)
    if not (tenant_id and settings.STANDARDS_TENANT_ORIGINS):
        return origins
    if tenant_id in settings.CORS_UNTRUSTED_LABELS or "." in tenant_id:
        return origins
    content = _content_origin()
    for root in (settings.ROOT_DOMAIN, settings.ADMIN_ROOT_DOMAIN):
        origin = f"https://{tenant_id}.{root}"
        if origin != content and origin not in origins:
            origins.append(origin)
    return origins
