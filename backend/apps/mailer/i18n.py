"""Which language an email goes out in.

The person's own choice (`Member.email_language`, set when they're invited or on the
admin People page) wins. Without one, the tenant's default (`branding.emailLanguage`,
set on the admin Branding page) applies, and then English. Only "en" and "es" exist;
anything else reads as English.
"""

from .content import LANGS


def lang_for(member=None, tenant=None) -> str:
    own = getattr(member, "email_language", "") if member is not None else ""
    if own in LANGS:
        return own
    if tenant is None and member is not None:
        tenant = member.tenant
    branding = getattr(tenant, "branding", None) or {}
    default = branding.get("emailLanguage", "") if isinstance(branding, dict) else ""
    return default if default in LANGS else "en"


_MESES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)  # fmt: skip


def long_date(day, lang: str) -> str:
    """A date as people write it: "December 5, 2026" / "5 de diciembre de 2026"."""
    if lang == "es":
        return f"{day.day} de {_MESES[day.month - 1]} de {day.year}"
    return day.strftime("%B %-d, %Y")
