"""Handle rules: a game name, never a real one.

A handle can't contain the member's name, email or employer, can't impersonate the
platform, and can't be a slur. The word list is small on purpose: it blocks the obvious,
and staff remove the rest (`DELETE /api/arcade/handles/<handle>` as superadmin).
"""

import re

from rest_framework.exceptions import ValidationError

PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_]{2,15}$")
RESERVED = {"admin", "soteria", "forge", "staff", "support", "official", "moderator", "system"}
BLOCKED = {
    "fuck",
    "shit",
    "cunt",
    "bitch",
    "nigg",
    "fag",
    "rape",
    "nazi",
    "hitler",
    "whore",
    "slut",
    "dick",
    "cock",
    "pussy",
    "kike",
    "spic",
    "chink",
    "retard",
}
LEET = str.maketrans("013457@$!", "oieastasi")


def _tokens(*values: str) -> set[str]:
    words = set()
    for value in values:
        for word in re.split(r"[^a-z0-9]+", (value or "").lower()):
            if len(word) >= 3:
                words.add(word)
    return words


def check(handle, *, member) -> str:
    if not isinstance(handle, str) or not PATTERN.match(handle):
        raise ValidationError({"handle": ["3 to 16 letters, digits or _, starting with a letter."]})
    plain = handle.lower().translate(LEET).replace("_", "")
    if any(word in plain for word in RESERVED | BLOCKED):
        raise ValidationError({"handle": ["Pick a different handle."]})
    personal = _tokens(
        member.display_name,
        member.email.split("@")[0],
        member.email.split("@")[-1].split(".")[0],
        member.tenant_id or "",
        member.tenant.name if member.tenant_id else "",
    )
    if any(word in handle.lower() for word in personal):
        raise ValidationError({"handle": ["Leave your name and your employer out of your handle."]})
    return handle
