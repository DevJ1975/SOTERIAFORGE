"""Queue GoHighLevel sync work inside the transaction that records the change.

Each helper is a no-op unless `GHL_ENABLED`, and each event has a key so a retried
request queues it once. Only the public academy tenant syncs.
"""

from django.conf import settings
from django.utils import timezone

from apps.tenants.library import PUBLIC_TENANT_ID

from .models import CrmEvent, CrmLink


def _queue(tenant_id: str, key: str, kind: str, ref: dict) -> None:
    if not settings.GHL_ENABLED or tenant_id != PUBLIC_TENANT_ID:
        return
    CrmEvent.objects.get_or_create(
        tenant_id=tenant_id,
        event_key=key,
        defaults={"kind": kind, "ref": ref, "next_attempt_at": timezone.now()},
    )


def registration_created(registration) -> None:
    _queue(
        registration.tenant_id,
        f"registration:{registration.pk}",
        CrmEvent.Kind.REGISTRATION,
        {"registration": str(registration.pk)},
    )


def lead_created(lead) -> None:
    _queue(lead.tenant_id, f"lead:{lead.pk}", CrmEvent.Kind.LEAD, {"lead": str(lead.pk)})


def member_erased(member) -> None:
    """Stop anything still queued for them and delete their GoHighLevel contact."""
    from apps.programs.models import Registration

    if member.tenant_id != PUBLIC_TENANT_ID:
        return
    registrations = [
        f"registration:{pk}"
        for pk in Registration.objects.filter(contact=member).values_list("pk", flat=True)
    ]
    CrmEvent.objects.filter(
        tenant_id=member.tenant_id, event_key__in=registrations, delivered_at__isnull=True
    ).update(skipped=True, delivered_at=timezone.now(), last_error="")
    link = CrmLink.objects.filter(
        tenant_id=member.tenant_id, kind=CrmLink.Kind.MEMBER_CONTACT, local_id=str(member.pk)
    ).first()
    if link is None:
        return
    # Queued even when the sync is now off: the contact exists, so it must go.
    CrmEvent.objects.get_or_create(
        tenant_id=member.tenant_id,
        event_key=f"contact.delete:{link.remote_id}",
        defaults={
            "kind": CrmEvent.Kind.CONTACT_DELETE,
            "ref": {"contact": link.remote_id},
            "next_attempt_at": timezone.now(),
        },
    )
    link.delete()
