"""Queue an email, try it at once, retry it later: the only way Forge sends email.

    outbox.send("password_reset", member.email, content.password_reset(...),
                tenant=member.tenant, member=member, urgent=True)

- The row is stored first, then delivered straight away (a savepoint keeps a mail
  failure from breaking the caller's transaction). Nothing here raises for a mail
  problem: a failed delivery stays queued for `manage.py send_queued_email`.
- Throttle: the mail host caps sends per hour and day (Bluehost: 200/hour and 500/day
  per mailbox). EMAIL_PER_HOUR / EMAIL_PER_DAY stay under that. Non-urgent mail
  (reminders, digests, certificates) stops EMAIL_URGENT_RESERVE short of the cap, so
  password resets, invites and sign-in codes still go out on a busy hour.
- Addresses on the do-not-send list (`EmailSuppression`) are never sent to.
- A "limit exceeded" answer from the mail host pauses all sending for a while.
- FORGE_EMAIL_TRANSPORT picks the mail host: "smtp" (Django's mail backend, e.g. a
  Bluehost mailbox) or "ghl" (GoHighLevel LC Email, see ghl_transport.py).
"""

import logging
import smtplib
import socket
from datetime import timedelta
from email.utils import make_msgid, parseaddr

from django.conf import settings
from django.core.cache import cache
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.utils import timezone

from apps.tenants import rls

from . import render as layout
from .content import Content
from .models import EmailSuppression, OutboundEmail

log = logging.getLogger(__name__)

PAUSE_KEY = "mailer:paused-until"
# Words in a mail host's refusal that mean "you're sending too much", not "bad address".
LIMIT_WORDS = ("exceeded", "limit", "too many", "rate", "quota")


class Throttled(Exception):
    pass


class Permanent(Exception):
    """The mail host refused this email for good (e.g. a malformed address)."""


def send(
    kind: str,
    to: str,
    content: Content,
    *,
    tenant=None,
    member=None,
    urgent: bool = False,
    attachment: dict | None = None,
    deliver_now: bool = True,
) -> OutboundEmail | None:
    """Queue one email to one address and (by default) try to deliver it now."""
    to = (to or "").strip()
    if not to:
        return None
    brand = layout.brand_for(tenant)
    text, html = layout.render(content, brand)
    now = timezone.now()
    with rls.bypass():
        email = OutboundEmail.objects.create(
            tenant=tenant,
            member=member,
            kind=kind,
            urgent=urgent,
            to_email=to,
            from_email=layout.from_header(brand),
            reply_to=settings.EMAIL_REPLY_TO,
            subject=content.subject[:300],
            text_body=text,
            html_body=html,
            attachment=attachment or {},
            next_attempt_at=now,
        )
        if is_suppressed(to):
            _finish(email, OutboundEmail.Status.SUPPRESSED, "address is on the do-not-send list")
            return email
    if deliver_now:
        try:
            with transaction.atomic():  # savepoint: a failure here never breaks the caller
                attempt(email)
        except Exception:
            log.exception("Email %s (%s) stays queued after an error", email.pk, kind)
    return email


def delivers() -> bool:
    """Whether email really leaves the server (a mail host is set up), not just the log."""
    if settings.EMAIL_TRANSPORT == "ghl":
        return bool(settings.GHL_TOKEN and settings.GHL_LOCATION_ID)
    backend = settings.MAILERS["default"]["BACKEND"]
    return not backend.endswith(("console.EmailBackend", "dummy.EmailBackend"))


def is_suppressed(address: str) -> bool:
    return EmailSuppression.objects.filter(email=address.strip().lower()).exists()


def suppress(address: str, reason: str, detail: str = "") -> None:
    address = address.strip().lower()
    with rls.bypass():
        EmailSuppression.objects.get_or_create(
            email=address, defaults={"reason": reason, "detail": detail[:300]}
        )


# --- Throttle -------------------------------------------------------------------


def paused_until():
    return cache.get(PAUSE_KEY)


def pause(minutes: int) -> None:
    until = timezone.now() + timedelta(minutes=minutes)
    cache.set(PAUSE_KEY, until, timeout=minutes * 60)
    log.warning("Outgoing email paused until %s (mail host limit)", until.isoformat())


def headroom(urgent: bool) -> int:
    """How many more emails may go out right now (a large number when unlimited)."""
    until = paused_until()
    if until and until > timezone.now():
        return 0
    reserve = 0 if urgent else settings.EMAIL_URGENT_RESERVE
    room = 10**9
    now = timezone.now()
    with rls.bypass():
        for limit, window in (
            (settings.EMAIL_PER_HOUR, timedelta(hours=1)),
            (settings.EMAIL_PER_DAY, timedelta(days=1)),
        ):
            if limit > 0:
                sent = OutboundEmail.objects.filter(sent_at__gte=now - window).count()
                room = min(room, limit - reserve - sent)
    return max(0, room)


# --- Delivery -------------------------------------------------------------------


def attempt(email: OutboundEmail) -> bool:
    """Try to deliver a queued email now. True when it went out."""
    if headroom(email.urgent) <= 0:
        _later(email, "waiting for the hourly or daily sending limit", throttled=True)
        return False
    email.attempts += 1
    try:
        email.message_id = _transmit(email)
    except Throttled as error:
        pause(settings.EMAIL_LIMIT_PAUSE_MINUTES)
        email.attempts -= 1  # the host's limit, not this email's fault
        _later(email, f"mail host limit: {error}", throttled=True)
        return False
    except Permanent as error:
        log.error("Email %s (%s) refused for good: %s", email.pk, email.kind, error)
        _finish(email, OutboundEmail.Status.FAILED, str(error))
        return False
    except Exception as error:  # connection trouble, auth, timeouts: try again later
        log.warning("Email %s (%s) not sent yet: %s", email.pk, email.kind, error)
        if email.attempts >= settings.EMAIL_MAX_ATTEMPTS:
            log.error(
                "Email %s (%s) gave up after %s attempts", email.pk, email.kind, email.attempts
            )
            _finish(email, OutboundEmail.Status.FAILED, _describe(error))
        else:
            _later(email, _describe(error))
        return False
    email.sent_at = timezone.now()
    _finish(email, OutboundEmail.Status.SENT, "")
    return True


def deliver_due(batch: int = 100) -> tuple[int, int]:
    """Send up to `batch` due queued emails, oldest urgent first. (sent, not sent)."""
    sent = waiting = 0
    for _ in range(batch):
        with rls.bypass(), transaction.atomic():
            # Row lock keeps two overlapping runs from sending the same email.
            email = (
                OutboundEmail.objects.select_for_update(skip_locked=True)
                .filter(status=OutboundEmail.Status.QUEUED, next_attempt_at__lte=timezone.now())
                .order_by("-urgent", "created_at")
                .first()
            )
            if email is None:
                break
            if attempt(email):
                sent += 1
            else:
                waiting += 1
                if headroom(True) <= 0:
                    break  # paused or at the hard cap: nothing else will go either
    return sent, waiting


def _transmit(email: OutboundEmail) -> str:
    if settings.EMAIL_TRANSPORT == "ghl":
        from . import ghl_transport

        return ghl_transport.transmit(
            email, _attachments(email), throttled=Throttled, permanent=Permanent
        )
    _, from_address = parseaddr(email.from_email)
    domain = from_address.rpartition("@")[2] or None
    message_id = make_msgid(domain=domain)
    message = EmailMultiAlternatives(
        subject=email.subject,
        body=email.text_body,
        from_email=email.from_email,
        to=[email.to_email],
        reply_to=[email.reply_to] if email.reply_to else None,
        headers={
            "Message-ID": message_id,
            "X-Forge-Email-Id": str(email.pk),
            "X-Forge-Kind": email.kind,
            # Tells vacation responders and ticket systems not to answer.
            "Auto-Submitted": "auto-generated",
            "X-Auto-Response-Suppress": "All",
        },
    )
    if email.html_body:
        message.attach_alternative(email.html_body, "text/html")
    for name, body, mimetype in _attachments(email):
        message.attach(name, body, mimetype)
    try:
        message.send(fail_silently=False)
    except smtplib.SMTPRecipientsRefused as error:
        code, reason = next(iter(error.recipients.values()), (0, b""))
        _raise_for(code, reason)
        raise
    except (smtplib.SMTPDataError, smtplib.SMTPSenderRefused) as error:
        _raise_for(error.smtp_code, error.smtp_error)
        raise
    return message_id


def _raise_for(code: int, reason) -> None:
    text = reason.decode("utf-8", "replace") if isinstance(reason, bytes) else str(reason)
    if any(word in text.lower() for word in LIMIT_WORDS):
        raise Throttled(f"{code} {text}"[:250])
    if 500 <= int(code or 0) < 600:
        raise Permanent(f"{code} {text}"[:250])


def _attachments(email: OutboundEmail):
    enrollment_id = (email.attachment or {}).get("certificate")
    if not enrollment_id:
        return []
    from apps.learning.models import Enrollment
    from apps.reports import certificates, logo

    with rls.bypass():
        enrollment = (
            Enrollment.objects.select_related("member", "course", "tenant")
            .filter(pk=enrollment_id, completed_at__isnull=False)
            .first()
        )
    if enrollment is None:
        return []
    tenant = enrollment.tenant
    with rls.bypass():  # reads (or issues) the certificate's check code
        pdf = certificates.render(tenant, [enrollment], logo.for_tenant(tenant))
    return [(certificates.filename(tenant, [enrollment]), pdf, "application/pdf")]


def _describe(error: Exception) -> str:
    if isinstance(error, smtplib.SMTPAuthenticationError):
        return "mail host refused the username/password (check EMAIL_HOST_USER/PASSWORD)"
    if isinstance(error, (socket.timeout, TimeoutError)):
        return "mail host timed out"
    return f"{type(error).__name__}: {error}"[:300]


def _later(email: OutboundEmail, why: str, *, throttled: bool = False) -> None:
    if throttled:
        delay = timedelta(minutes=5)
    else:
        delay = timedelta(seconds=min(6 * 3600, 60 * 2 ** min(email.attempts, 9)))
    email.next_attempt_at = timezone.now() + delay
    email.last_error = why[:300]
    with rls.bypass():
        email.save(update_fields=["attempts", "next_attempt_at", "last_error"])


def _finish(email: OutboundEmail, status: str, why: str) -> None:
    """Final state: drop the bodies (they may hold a sign-in link or code)."""
    email.status = status
    email.last_error = why[:300]
    email.text_body = email.html_body = ""
    if email.kind in SECRET_SUBJECT_KINDS:
        email.subject = email.kind.replace("_", " ")
    with rls.bypass():
        email.save()


# Their subject line holds the secret itself.
SECRET_SUBJECT_KINDS = {"sign_in_code"}
