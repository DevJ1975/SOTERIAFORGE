"""Deliver a queued email through GoHighLevel's LC Email (FORGE_EMAIL_TRANSPORT=ghl).

GHL only emails its own contacts, so each recipient is first upserted as a contact
in the GHL sub-account (tagged `GHL_EMAIL_CONTACT_TAG`), then the message is sent
through the conversations API. GHL keeps a copy of every email in that contact's
conversation, and handles bounces and unsubscribes itself.

GHL has no bounce mailbox for us to read, so `delivery_check()` (run by
`process_email_bounces`, every 15 minutes) asks GHL what happened to each recent
email instead: a bounce or a spam complaint marks the row bounced and puts the address
on the do-not-send list, like the IMAP path does for SMTP.
"""

import hashlib
import logging
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from apps.crm import ghl
from apps.tenants import rls

log = logging.getLogger(__name__)

CONTACT_CACHE_SECONDS = 24 * 3600


class NotConfigured(Exception):
    pass


def transmit(email, attachments: list[tuple[str, bytes, str]], *, throttled, permanent) -> str:
    """Send `email` (an OutboundEmail); returns GHL's message id.

    Raises `throttled` for GHL's rate limit and `permanent` for a refused request;
    anything else is left to the outbox to retry.
    """
    if not (settings.GHL_TOKEN and settings.GHL_LOCATION_ID):
        raise NotConfigured("GHL email needs GHL_TOKEN and GHL_LOCATION_ID")
    client = ghl.Client()
    try:
        contact_id = _contact(client, email)
        urls = client.upload_attachments(contact_id, attachments) if attachments else []
        return client.send_email(
            contact_id,
            to=email.to_email,
            email_from=settings.GHL_EMAIL_FROM or email.from_email,
            subject=email.subject,
            html=email.html_body,
            text=email.text_body,
            attachments=urls,
        )
    except ghl.GhlError as error:
        if error.status == 429:
            raise throttled(f"GHL rate limit: {error.detail}"[:250]) from error
        if error.status in (400, 404, 413, 415, 422):
            raise permanent(f"GHL refused the email: {error} {error.detail}"[:250]) from error
        if error.status in (401, 403):
            raise RuntimeError(
                "GHL refused the token (check GHL_TOKEN and its conversations scopes)"
            ) from error
        raise


def forget(address: str) -> bool:
    """Erasure: delete the GHL contact (and its email copies) for this address.

    Called while erasing a member. False when GHL could not be reached; the caller
    then logs it so the contact can be deleted in GHL by hand.
    """
    if settings.EMAIL_TRANSPORT != "ghl" or not (settings.GHL_TOKEN and settings.GHL_LOCATION_ID):
        return True
    address = address.strip().lower()
    key = _cache_key(address)
    client = ghl.Client()
    try:
        contact_id = cache.get(key) or client.find_contact(address)
        if contact_id:
            client.delete_contact(contact_id)
    except ghl.GhlError as error:
        log.error("Erasure: GHL contact for a Forge email recipient not deleted: %s", error)
        return False
    cache.delete(key)
    return True


def _cache_key(address: str) -> str:
    return "mailer:ghl-contact:" + hashlib.sha256(address.encode()).hexdigest()


def _contact(client: ghl.Client, email) -> str:
    address = email.to_email.strip().lower()
    key = _cache_key(address)
    contact_id = cache.get(key)
    if contact_id:
        return contact_id
    # Email only: a name here would overwrite one the sales team keeps in GHL.
    contact_id = client.upsert_contact(ghl.Contact(email=address))
    if settings.GHL_EMAIL_CONTACT_TAG:
        client.add_tags(contact_id, [settings.GHL_EMAIL_CONTACT_TAG])
    cache.set(key, contact_id, CONTACT_CACHE_SECONDS)
    return contact_id


# --- Delivery check (bounces) --------------------------------------------------------

# GHL's email statuses (LC Email runs on Mailgun). Anything else ("sent", "pending",
# "scheduled") means "not decided yet": we ask again next run.
DELIVERED = {"delivered", "opened", "clicked", "read"}
BOUNCED = {"bounced", "failed", "undelivered", "rejected"}
COMPLAINED = {"complained", "spam"}
# Mail servers give up on a soft bounce within a day or two; after that a still-"sent"
# email is as good as delivered, so we stop asking.
CHECK_FOR = timedelta(days=3)
# GHL allows 100 calls per 10 seconds per location; one run stays far below that.
CHECK_BATCH = 200
SETTLED_SECONDS = 4 * 24 * 3600


def _settled_key(email_id) -> str:
    return f"mailer:ghl-settled:{email_id}"


def delivery_check() -> tuple[int, int]:
    """Ask GHL about recently sent emails. Returns (checked, addresses suppressed)."""
    from .models import EmailSuppression, OutboundEmail
    from .outbox import suppress

    if not (settings.GHL_TOKEN and settings.GHL_LOCATION_ID):
        return 0, 0
    since = timezone.now() - CHECK_FOR
    # Platform-wide sweep across every tenant's sent mail (a cron, no request user).
    with rls.bypass():
        rows = list(
            OutboundEmail.objects.filter(
                status=OutboundEmail.Status.SENT, sent_at__gte=since, bounced_at__isnull=True
            )
            .exclude(message_id="")
            .exclude(message_id__startswith="<")  # an SMTP Message-ID, not GHL's
            .order_by("sent_at")[: CHECK_BATCH * 2]
        )
    # Emails already known to be delivered are skipped without a call (the cache
    # remembers them for longer than CHECK_FOR, so no migration is needed for this).
    rows = [r for r in rows if not cache.get(_settled_key(r.pk))][:CHECK_BATCH]
    client = ghl.Client()
    checked = suppressed = 0
    for row in rows:
        try:
            record = client.get_email(row.message_id)
        except ghl.GhlError as error:
            if error.status in (401, 403):
                # One clear line instead of 200: the token lacks the read scope.
                log.warning(
                    "GHL delivery check refused (HTTP %s): give the Forge Email token the "
                    "conversations/message.readonly scope",
                    error.status,
                )
                break
            log.info("GHL delivery check failed for %s: %s", row.pk, error)
            continue
        checked += 1
        status = str(record.get("status") or "").lower()
        if status in DELIVERED:
            cache.set(_settled_key(row.pk), True, timeout=SETTLED_SECONDS)
            continue
        if status not in BOUNCED | COMPLAINED:
            continue
        complaint = status in COMPLAINED
        detail = f"GHL: {status} {record.get('error') or ''}".strip()[:300]
        with rls.bypass():
            OutboundEmail.objects.filter(pk=row.pk).update(
                status=OutboundEmail.Status.BOUNCED,
                bounced_at=timezone.now(),
                last_error=detail,
            )
        suppress(
            row.to_email,
            EmailSuppression.Reason.COMPLAINT if complaint else EmailSuppression.Reason.HARD_BOUNCE,
            detail,
        )
        log.warning("Stopped emailing %s: %s", row.to_email.rpartition("@")[2], detail)
        suppressed += 1
    return checked, suppressed
