"""How a player appears on the cross-company boards: first initial and last name.

"Jamie Lee" -> "J. Lee"; "Ana María de la Cruz" -> "A. Cruz"; "Prince" -> "P."
An email, a blank name or "Deleted user" gives no name, and a member with no name is
not shown. Suffixes (Jr., III) are dropped so the last name is the family name.
"""

import re

MAX = 40
SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v", "phd", "md", "csp"}
NO_NAME = {"deleted user"}


def board_name(display_name: str) -> str:
    name = " ".join((display_name or "").split())
    if not name or "@" in name or name.lower() in NO_NAME:
        return ""
    if name.count(",") == 1:  # "Lee, Jamie" is "Jamie Lee"
        last, first = (part.strip() for part in name.split(","))
        if last and first and first.lower().strip(".") not in SUFFIXES:
            name = f"{first} {last}"
    words = [w for w in re.split(r"[\s,]+", name) if w]
    while len(words) > 1 and words[-1].lower().strip(".") in SUFFIXES:
        words.pop()
    first = next((c for c in words[0] if c.isalpha()), "")
    if not first:
        return ""
    if len(words) == 1:
        return f"{first.upper()}."
    last = words[-1]
    return f"{first.upper()}. {last[:1].upper()}{last[1:]}"[:MAX]
