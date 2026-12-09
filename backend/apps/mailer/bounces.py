"""Bounce handling for a plain mailbox (Bluehost has no bounce webhooks).

When an email can't be delivered, the receiving side sends a delivery status
notification (RFC 3464, `multipart/report; report-type=delivery-status`) back to the
sending mailbox. `manage.py process_email_bounces` reads new messages there over IMAP:

- `Action: failed` with a 5.x.x status is a hard bounce: the address goes on the
  do-not-send list and the matching `OutboundEmail` is marked bounced.
- 4.x.x (mailbox full, try later) and delays are only logged.
- Spam complaints in ARF format (`report-type=feedback-report`) also suppress.

The original email is matched by its `X-Forge-Email-Id` header, which most bounce
notices quote back.
"""

import email
import email.policy
import imaplib
import logging
import re
from dataclasses import dataclass
from email.message import EmailMessage

from django.conf import settings
from django.utils import timezone

from apps.tenants import rls

from .models import EmailSuppression, OutboundEmail
from .outbox import suppress

log = logging.getLogger(__name__)

ID_HEADER = re.compile(r"^X-Forge-Email-Id:\s*([0-9a-fA-F-]{36})", re.MULTILINE | re.IGNORECASE)


@dataclass(frozen=True)
class Bounce:
    recipient: str
    status: str  # e.g. "5.1.1"
    hard: bool
    complaint: bool
    diagnostic: str
    email_id: str


def parse(raw: bytes) -> list[Bounce]:
    """The failed recipients in one bounce or complaint message (empty if neither)."""
    message = email.message_from_bytes(raw, policy=email.policy.default)
    if message.get_content_type() != "multipart/report":
        return []
    report_type = (message.get_param("report-type") or "").lower()
    email_id = _original_id(message)
    if report_type == "feedback-report":
        return _complaints(message, email_id)
    if report_type != "delivery-status":
        return []
    found = []
    for part in message.walk():
        if part.get_content_type() != "message/delivery-status":
            continue
        for fields in _status_blocks(part):
            action = fields.get("action", "").lower()
            status = fields.get("status", "")
            recipient = _address(fields.get("final-recipient") or fields.get("original-recipient"))
            if action != "failed" or not recipient:
                continue
            found.append(
                Bounce(
                    recipient=recipient,
                    status=status,
                    hard=status.startswith("5"),
                    complaint=False,
                    diagnostic=fields.get("diagnostic-code", "")[:300],
                    email_id=email_id,
                )
            )
    return found


def _status_blocks(part: EmailMessage) -> list[dict]:
    """The per-message and per-recipient field groups of a message/delivery-status part.

    The stdlib parses this content type as a list of header blocks; fall back to
    splitting the raw text on blank lines when it doesn't.
    """
    blocks = []
    payload = part.get_payload()
    if isinstance(payload, list):
        for block in payload:
            blocks.append({k.lower(): str(v) for k, v in block.items()})
        return blocks
    text = payload if isinstance(payload, str) else ""
    for chunk in re.split(r"\r?\n\r?\n", text):
        fields = {}
        for line in chunk.splitlines():
            name, sep, value = line.partition(":")
            if sep:
                fields[name.strip().lower()] = value.strip()
        if fields:
            blocks.append(fields)
    return blocks


def _complaints(message: EmailMessage, email_id: str) -> list[Bounce]:
    for part in message.walk():
        if part.get_content_type() != "message/feedback-report":
            continue
        for fields in _status_blocks(part):
            recipient = _address(fields.get("original-rcpt-to", ""))
            if recipient:
                return [Bounce(recipient, "", True, True, "spam complaint", email_id)]
    return []


def _original_id(message: EmailMessage) -> str:
    for part in message.walk():
        if part.get_content_type() in {"text/rfc822-headers", "message/rfc822"}:
            match = ID_HEADER.search(part.as_string())
            if match:
                return match.group(1).lower()
    match = ID_HEADER.search(message.as_string())
    return match.group(1).lower() if match else ""


def _address(value: str) -> str:
    """'rfc822; Someone@Example.com' -> 'someone@example.com'."""
    value = (value or "").split(";", 1)[-1].strip().strip("<>").lower()
    return value if "@" in value else ""


def record(bounce: Bounce) -> bool:
    """Act on one bounce. True when the address was put on the do-not-send list."""
    with rls.bypass():
        if bounce.email_id:
            OutboundEmail.objects.filter(pk=bounce.email_id).update(
                status=OutboundEmail.Status.BOUNCED,
                bounced_at=timezone.now(),
                last_error=f"{bounce.status} {bounce.diagnostic}".strip()[:300],
            )
        if not bounce.hard:
            log.info("Soft bounce for %s (%s)", bounce.recipient, bounce.status)
            return False
    reason = (
        EmailSuppression.Reason.COMPLAINT
        if bounce.complaint
        else EmailSuppression.Reason.HARD_BOUNCE
    )
    suppress(bounce.recipient, reason, f"{bounce.status} {bounce.diagnostic}".strip())
    log.warning("Stopped emailing %s: %s %s", bounce.recipient, bounce.status, bounce.diagnostic)
    return True


def poll_mailbox() -> tuple[int, int]:
    """Read unseen messages in the bounce mailbox. (messages read, addresses suppressed)."""
    host = settings.EMAIL_BOUNCE_IMAP_HOST
    if not host:
        return 0, 0
    read = suppressed = 0
    with imaplib.IMAP4_SSL(host, settings.EMAIL_BOUNCE_IMAP_PORT, timeout=30) as imap:
        imap.login(settings.EMAIL_BOUNCE_IMAP_USER, settings.EMAIL_BOUNCE_IMAP_PASSWORD)
        imap.select(settings.EMAIL_BOUNCE_IMAP_FOLDER)
        _, data = imap.search(None, "UNSEEN")
        for number in (data[0] or b"").split()[:500]:
            _, parts = imap.fetch(number, "(RFC822)")
            raw = next((p[1] for p in parts if isinstance(p, tuple)), b"")
            read += 1
            for bounce in parse(raw):
                suppressed += record(bounce)
            # Fetching RFC822 marks it seen, so the next run skips it.
    return read, suppressed
