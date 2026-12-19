"""Queue push notifications and send them.

`queue()` writes outbox rows inside the caller's transaction and, once it commits,
sends them from a background thread. `manage.py send_push` (a cron) picks up anything
that thread didn't finish.

A message goes to every device the member has: iPhones and iPads through Apple (APNs),
Android phones and tablets through Google (FCM). Each service is switched on by its own
key; a device whose service has no key is left out, and a message with nowhere left to
go is marked skipped.
"""

import logging
import threading
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, close_old_connections, transaction
from django.utils import timezone

from apps.tenants.rls import bypass

from . import apns, fcm
from .models import PushDevice, PushMessage

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 5


def queue(tenant, members, *, kind: str, key: str, title: str, body: str, link: str = "") -> int:
    """One message per member who has the app. Returns how many were queued.
    `tenant` is a Tenant or its id."""
    ids = {m.pk for m in members}
    with_app = set(
        PushDevice.objects.filter(member_id__in=ids, disabled_at__isnull=True).values_list(
            "member_id", flat=True
        )
    )
    now = timezone.now()
    queued = 0
    for member_id in with_app:
        try:
            with transaction.atomic():
                PushMessage.objects.create(
                    tenant_id=getattr(tenant, "pk", tenant),
                    member_id=member_id,
                    kind=kind,
                    key=key[:200],
                    title=title[:120],
                    body=body[:300],
                    link=link[:300],
                    next_attempt_at=now,
                )
            queued += 1
        except IntegrityError:  # already queued under this key
            continue
    if queued and settings.PUSH_SEND_ON_COMMIT:
        transaction.on_commit(send_soon)
    return queued


def send_soon() -> None:
    threading.Thread(target=_send_in_thread, daemon=True, name="forge-push").start()


def _send_in_thread() -> None:
    try:
        send_due()
    except Exception:
        logger.exception("push send failed; the send_push cron will retry")
    finally:
        close_old_connections()


def send_due(limit: int = 200) -> dict:
    """Send up to `limit` due messages. Safe to run from several places at once."""
    counts = {"sent": 0, "skipped": 0, "failed": 0}
    if not apns.enabled() and not fcm.enabled():
        with bypass():
            counts["skipped"] = PushMessage.objects.filter(
                sent_at__isnull=True, skipped=False
            ).update(skipped=True, last_error="Push is not configured")
        return counts
    # One HTTP/2 client serves both: Apple needs HTTP/2, and Google is happy with it.
    with bypass(), apns.client() as http:
        for _ in range(limit):
            with transaction.atomic():
                message = (
                    PushMessage.objects.select_for_update(skip_locked=True)
                    .filter(
                        sent_at__isnull=True, skipped=False, next_attempt_at__lte=timezone.now()
                    )
                    .order_by("next_attempt_at")
                    .first()
                )
                if message is None:
                    break
                counts[_deliver(http, message)] += 1
    return counts


def _platforms() -> set[str]:
    """The push services that have a key on this server."""
    on = set()
    if apns.enabled():
        on.add(PushDevice.Platform.IOS)
    if fcm.enabled():
        on.add(PushDevice.Platform.ANDROID)
    return on


def _send_one(http, device: PushDevice, message: PushMessage) -> apns.Result:
    if device.platform == PushDevice.Platform.ANDROID:
        return fcm.send(
            http,
            token=device.token,
            body=fcm.payload(device.token, message.title, message.body, message.link),
        )
    return apns.send(
        http,
        token=device.token,
        environment=device.environment,
        topic=device.bundle_id,
        body=apns.payload(message.title, message.body, message.link),
    )


def _deliver(http, message: PushMessage) -> str:
    devices = list(
        PushDevice.objects.filter(
            member_id=message.member_id, disabled_at__isnull=True, platform__in=_platforms()
        )
    )
    if not devices:
        message.skipped = True
        message.last_error = "No devices"
        message.save(update_fields=["skipped", "last_error"])
        return "skipped"
    delivered = retry = False
    reason = ""
    for device in devices:
        result = _send_one(http, device, message)
        if result.ok:
            delivered = True
        elif result.gone:
            device.disabled_at = timezone.now()
            device.save(update_fields=["disabled_at"])
        else:
            retry = retry or result.retry
            reason = result.reason
    message.attempts += 1
    if delivered:
        message.sent_at = timezone.now()
        message.save(update_fields=["attempts", "sent_at"])
        return "sent"
    if retry and message.attempts < MAX_ATTEMPTS:
        message.next_attempt_at = timezone.now() + timedelta(minutes=2**message.attempts)
        message.last_error = reason[:200]
        message.save(update_fields=["attempts", "next_attempt_at", "last_error"])
        return "failed"
    message.skipped = True
    message.last_error = (reason or "Every device is gone")[:200]
    message.save(update_fields=["attempts", "skipped", "last_error"])
    return "skipped"


# --- What the apps are told ----------------------------------------------------------
APP_SCHEME = "forgeimmersive"


def training_assigned(enrollment) -> None:
    course = enrollment.course
    due = f" Due {enrollment.due_at:%b %-d}." if enrollment.due_at else ""
    queue(
        enrollment.tenant,
        [enrollment.member],
        kind=PushMessage.Kind.TRAINING_ASSIGNED,
        key=f"assigned:{enrollment.pk}",
        title="New training",
        body=f"{course.title}.{due}",
        link=f"{APP_SCHEME}://training?course={course.pk}",
    )


def training_due(tenant_id, member, *, key: str, subject: str) -> None:
    queue(
        tenant_id,
        [member],
        kind=PushMessage.Kind.TRAINING_DUE,
        key=f"due:{key}",
        title=subject,
        body="Open Forge to see what's due.",
        link=f"{APP_SCHEME}://training",
    )


def class_started(session, members) -> None:
    queue(
        session.tenant,
        members,
        kind=PushMessage.Kind.CLASS_STARTED,
        key=f"class:{session.pk}",
        title="Your class is starting",
        body=f"{session.title}. Tap to join.",
        link=f"{APP_SCHEME}://join?code={session.join_code}&tenant={session.tenant_id}",
    )
