"""Lay out a `Content` as HTML + plain text in the tenant's branding.

The tenant's logo (`branding.logoUrl`), primary color
(`branding.colors["--assurance-color-primary"]`, hex only) and sender name
(`branding.emailFromName`, else "<tenant> via Soteria Forge") are used; anything
missing falls back to Soteria Forge's own. The From address itself is always
DEFAULT_FROM_EMAIL, the mailbox SPF/DKIM/DMARC cover.
"""

import re
from dataclasses import dataclass
from email.utils import formataddr, parseaddr

from django.conf import settings
from django.template.loader import render_to_string

from .content import Content

FORGE_NAME = "Soteria Forge"
FORGE_COLOR = "#DC481B"  # --sf-ember
HEX = re.compile(r"#(?:[0-9a-fA-F]{3}){1,2}")
# Header injection guard for display names: no line breaks, sane length.
UNSAFE_NAME = re.compile(r"[\r\n\"<>]")


@dataclass(frozen=True)
class Brand:
    org: str
    sender_name: str
    color: str
    logo_url: str


def brand_for(tenant) -> Brand:
    if tenant is None:
        return Brand("", FORGE_NAME, FORGE_COLOR, settings.EMAIL_LOGO_URL)
    branding = tenant.branding or {}
    color = ((branding.get("colors") or {}).get("--assurance-color-primary") or "").strip()
    logo = (branding.get("logoUrl") or "").strip()
    name = UNSAFE_NAME.sub("", (branding.get("emailFromName") or "").strip())[:100]
    org = tenant.name
    return Brand(
        org=org,
        sender_name=name or f"{UNSAFE_NAME.sub('', org)[:70]} via {FORGE_NAME}",
        color=color if HEX.fullmatch(color) else FORGE_COLOR,
        logo_url=logo if logo.startswith("https://") else settings.EMAIL_LOGO_URL,
    )


def from_header(brand: Brand) -> str:
    _, address = parseaddr(settings.DEFAULT_FROM_EMAIL)
    return formataddr((brand.sender_name, address))


def render(content: Content, brand: Brand) -> tuple[str, str]:
    """(text, html)."""
    context = {"c": content, "brand": brand, "support": settings.EMAIL_REPLY_TO}
    text = render_to_string("mailer/email.txt", context)
    html = render_to_string("mailer/email.html", context)
    # Templates leave runs of blank lines where optional parts are empty.
    text = re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"
    return text, html
