"""Deliver a queued email through GoHighLevel's LC Email (FORGE_EMAIL_TRANSPORT=ghl).

GHL only emails its own contacts, so each recipient is first upserted as a contact
in the GHL sub-account (tagged `GHL_EMAIL_CONTACT_TAG`), then the message is sent
through the conversations API. GHL keeps a copy of every email in that contact's
conversation, and handles bounces and unsubscribes itself.
"""

import hashlib
import logging

from django.conf import settings
from django.core.cache import cache

from apps.crm import ghl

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
