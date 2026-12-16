"""Queue push notifications and send them.

`queue()` writes outbox rows inside the caller's transaction and, once it commits,
sends them from a background thread. `manage.py send_push` (a cron) picks up anything
that thread didn't finish.
"""

import logging
import threading
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, close_old_connections, transaction
from django.utils import timezone

from apps.tenants.rls import bypass

from . import apns
from .models import Announcement, PushDevice, PushMessage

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
    if not apns.enabled():
        with bypass():
            counts["skipped"] = PushMessage.objects.filter(
                sent_at__isnull=True, skipped=False
            ).update(skipped=True, last_error="APNs is not configured")
        return counts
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


def _deliver(http, message: PushMessage) -> str:
    devices = list(PushDevice.objects.filter(member_id=message.member_id, disabled_at__isnull=True))
    if not devices:
        message.skipped = True
        message.last_error = "No devices"
        message.save(update_fields=["skipped", "last_error"])
        return "skipped"
    body = apns.payload(message.title, message.body, message.link)
    delivered = retry = False
    reason = ""
    for device in devices:
        result = apns.send(
            http,
            token=device.token,
            environment=device.environment,
            topic=device.bundle_id,
            body=body,
        )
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


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def announce(announcement: Announcement) -> Announcement:
    """Push a new announcement to everyone it is for, and record how many that was.

    A tenant's announcement goes to that tenant's active members; one with no tenant
    (from Soteria Forge) to the active members of every active tenant. Call inside the
    transaction that saved it. Members without the app see it in Updates next time.
    """
    from apps.accounts.models import Member
    from apps.tenants.models import Tenant

    now = timezone.now()
    with bypass():
        members = Member.objects.filter(status=Member.Status.ACTIVE, tenant__isnull=False).exclude(
            access_expires_at__lte=now
        )
        if announcement.tenant_id:
            members = members.filter(tenant_id=announcement.tenant_id)
        else:
            members = members.filter(tenant__status=Tenant.Status.ACTIVE)
        by_tenant: dict[str, list] = {}
        for member in members.only("id", "tenant_id"):
            by_tenant.setdefault(member.tenant_id, []).append(member)
        pushed = 0
        for tenant_id, people in by_tenant.items():
            pushed += queue(
                tenant_id,
                people,
                kind=PushMessage.Kind.ANNOUNCEMENT,
                key=f"announce:{announcement.pk}",
                title=announcement.title,
                # A notification holds 300 characters; Updates has the whole text.
                body=_clip(announcement.body, 300),
                link=f"{APP_SCHEME}://updates?id={announcement.pk}",
            )
        announcement.audience = sum(len(p) for p in by_tenant.values())
        announcement.pushed = pushed
        announcement.save(update_fields=["audience", "pushed"])
    return announcement
