"""Announcements: messages from a company's admins, or from Soteria Forge, to the
people in a company. They are listed in the app's Messages (so nobody misses one with
notifications off) and, when the sender asks, also sent as a push.

The push goes through the same outbox as every other notification (push.queue), so a
retry, a dead device token and a missing APNs key are handled in one place.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Member, Role
from apps.tenants.models import Tenant
from apps.tenants.rls import bypass

from . import push
from .models import Announcement, PushMessage

LEARNER_ROLES = (Role.LEARNER, Role.B2C_CUSTOMER)
STAFF_ROLES = (Role.TENANT_ADMIN, Role.INSTRUCTOR)

# A company's admins can send this many a day. Push is a privilege people turn off
# fast when it's abused; past this, the next one waits until tomorrow.
DAILY_LIMIT = 10

# Where a tap on the push goes in the app.
INBOX_LINK = f"{push.APP_SCHEME}://messages"


def roles_for(audience: str) -> tuple[str, ...]:
    if audience == Announcement.Audience.LEARNERS:
        return LEARNER_ROLES
    if audience == Announcement.Audience.STAFF:
        return STAFF_ROLES
    return LEARNER_ROLES + STAFF_ROLES


def visible_to(member: Member, tenant_id) -> list[Announcement]:
    """What `member` sees in Messages: the company's live announcements for their role."""
    audiences = [Announcement.Audience.EVERYONE]
    if member.role in LEARNER_ROLES:
        audiences.append(Announcement.Audience.LEARNERS)
    if member.role in STAFF_ROLES or member.is_superadmin:
        audiences.append(Announcement.Audience.STAFF)
    return list(
        Announcement.objects.filter(
            tenant_id=tenant_id, removed_at__isnull=True, audience__in=audiences
        )[:50]
    )


def sent_today(tenant_id) -> int:
    since = timezone.now() - timedelta(days=1)
    return Announcement.objects.filter(
        tenant_id=tenant_id, from_platform=False, created_at__gte=since
    ).count()


def send(
    tenant: Tenant,
    *,
    title: str,
    body: str,
    link: str = "",
    audience: str = Announcement.Audience.EVERYONE,
    notify: bool = True,
    sender: Member | None = None,
    from_platform: bool = False,
    batch: uuid.UUID | None = None,
) -> Announcement:
    """Store one announcement for `tenant` and, with `notify`, push it to everyone in
    the audience who has the app. Call inside the request's transaction."""
    announcement = Announcement.objects.create(
        tenant=tenant,
        batch=batch or uuid.uuid4(),
        from_platform=from_platform,
        audience=audience,
        title=title,
        body=body,
        link=link,
        sent_push=notify,
        created_by=sender,
    )
    if notify:
        members = Member.objects.filter(
            tenant=tenant, status=Member.Status.ACTIVE, role__in=roles_for(audience)
        ).only("pk")
        # The push shows the first line or so; the whole message is in the app.
        announcement.pushed_to = push.queue(
            tenant,
            members,
            kind=PushMessage.Kind.ANNOUNCEMENT,
            key=f"announcement:{announcement.pk}",
            title=title,
            body=body,
            link=f"{INBOX_LINK}?id={announcement.pk}",
        )
        announcement.save(update_fields=["pushed_to"])
    return announcement


def send_from_platform(
    tenants: Iterable[Tenant], *, sender: Member, **message
) -> tuple[uuid.UUID, int, int]:
    """One Forge message to each company in `tenants`. Returns (batch, companies, pushes)."""
    batch = uuid.uuid4()
    companies = pushes = 0
    with bypass(), transaction.atomic():
        for tenant in tenants:
            row = send(tenant, sender=sender, from_platform=True, batch=batch, **message)
            companies += 1
            pushes += row.pushed_to
    return batch, companies, pushes


def json(announcement: Announcement, *, staff: bool = False) -> dict:
    out = {
        "id": str(announcement.id),
        "title": announcement.title,
        "body": announcement.body,
        "link": announcement.link or None,
        "fromForge": announcement.from_platform,
        "audience": announcement.audience,
        "createdAt": announcement.created_at.isoformat(),
    }
    if staff:
        out["sentPush"] = announcement.sent_push
        out["pushedTo"] = announcement.pushed_to
        out["removed"] = announcement.removed_at is not None
    return out
