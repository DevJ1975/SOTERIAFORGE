"""Scrub secrets and personal data from Sentry events before they leave the server.

`send_default_pii=False` already drops cookies, users and IPs; this also removes
request bodies (passwords, codes, learner answers), auth headers and token-like
query parameters, which Sentry would otherwise attach to a 500.
"""

import re

_SECRET_KEYS = re.compile(
    r"pass(word)?|secret|token|code|pin|authorization|cookie|challenge|refresh|access|key",
    re.IGNORECASE,
)
FILTERED = "[Filtered]"


def _scrub_mapping(data):
    if not isinstance(data, dict):
        return data
    return {k: (FILTERED if _SECRET_KEYS.search(str(k)) else v) for k, v in data.items()}


def _scrub_query(query):
    if isinstance(query, str):
        parts = []
        for pair in query.split("&"):
            name, sep, _value = pair.partition("=")
            parts.append(f"{name}={FILTERED}" if sep and _SECRET_KEYS.search(name) else pair)
        return "&".join(parts)
    if isinstance(query, list):
        return [
            [k, FILTERED] if isinstance(k, str) and _SECRET_KEYS.search(k) else [k, v]
            for k, v in query
        ]
    return query


def before_send(event, _hint):
    request = event.get("request")
    if isinstance(request, dict):
        if "data" in request:
            request["data"] = FILTERED
        request.pop("cookies", None)
        request["headers"] = _scrub_mapping(request.get("headers") or {})
        if "query_string" in request:
            request["query_string"] = _scrub_query(request["query_string"])
    for crumb in (event.get("breadcrumbs") or {}).get("values", []):
        if isinstance(crumb.get("data"), dict):
            crumb["data"] = _scrub_mapping(crumb["data"])
    return event
