"""Turn one queued `CrmEvent` into GoHighLevel calls.

Each handler reads the current Forge rows (the event holds ids only) and is safe to
repeat: contacts are upserted by email, and opportunities by the id we stored.
"""

from django.conf import settings

from apps.accounts.models import Member
from apps.programs.models import Registration

from .ghl import Client, Contact
from .models import CrmEvent, CrmLink, Lead

BRAND_TAG = "soteria-forge"
OPT_IN_TAG = "sf-marketing-opt-in"


class Skip(Exception):
    """Nothing to send any more (e.g. the person was erased)."""


def _link(tenant_id, kind: str, local_id) -> CrmLink | None:
    return CrmLink.objects.filter(tenant_id=tenant_id, kind=kind, local_id=str(local_id)).first()


def _remember(tenant_id, kind: str, local_id, remote_id: str) -> None:
    CrmLink.objects.update_or_create(
        tenant_id=tenant_id,
        kind=kind,
        local_id=str(local_id),
        defaults={"remote_id": remote_id},
    )


def _pipeline(prefix: str) -> tuple[str, str] | None:
    pipeline = getattr(settings, f"GHL_{prefix}_PIPELINE_ID")
    stage = getattr(settings, f"GHL_{prefix}_STAGE_ID")
    return (pipeline, stage) if pipeline and stage else None


def _erased(member: Member) -> bool:
    return member.status == Member.Status.DEACTIVATED and member.email.endswith("@deleted.invalid")


def send_registration(client: Client, event: CrmEvent) -> None:
    registration = (
        Registration.objects.select_related("contact", "offering__program")
        .filter(pk=event.ref["registration"])
        .first()
    )
    if registration is None or _erased(registration.contact):
        raise Skip
    member, offering = registration.contact, registration.offering
    program = offering.program
    contact_id = client.upsert_contact(
        Contact(
            email=member.email,
            name=member.display_name,
            phone=registration.phone,
            company=registration.company_name,
            source="Soteria Forge academy",
        )
    )
    _remember(event.tenant_id, CrmLink.Kind.MEMBER_CONTACT, member.pk, contact_id)
    tags = [BRAND_TAG, "sf-academy", f"sf-program-{program.slug}", f"sf-{registration.kind}"]
    if member.marketing_opt_in_at:
        tags.append(OPT_IN_TAG)
    client.add_tags(contact_id, tags)

    pipeline = _pipeline("REGISTRATION")
    if pipeline is None or registration.status != Registration.Status.CONFIRMED:
        return
    who = registration.company_name or member.display_name or member.email
    existing = _link(event.tenant_id, CrmLink.Kind.REGISTRATION_OPPORTUNITY, registration.pk)
    opportunity_id = client.upsert_opportunity(
        contact_id=contact_id,
        pipeline_id=pipeline[0],
        stage_id=pipeline[1],
        name=f"{program.title} — {offering.name}: {who}",
        value=program.price_cents * registration.seats / 100,
        opportunity_id=existing.remote_id if existing else "",
    )
    _remember(
        event.tenant_id, CrmLink.Kind.REGISTRATION_OPPORTUNITY, registration.pk, opportunity_id
    )


def send_lead(client: Client, event: CrmEvent) -> None:
    lead = Lead.objects.filter(pk=event.ref["lead"]).first()
    if lead is None:
        raise Skip
    contact_id = client.upsert_contact(
        Contact(
            email=lead.email,
            name=lead.name,
            phone=lead.phone,
            company=lead.company,
            source="Soteria Forge storefront",
        )
    )
    _remember(event.tenant_id, CrmLink.Kind.LEAD_CONTACT, lead.pk, contact_id)
    support = lead.kind == Lead.Kind.SUPPORT
    tags = [BRAND_TAG, "sf-support"] if support else [BRAND_TAG, "sf-lead", "sf-b2b"]
    if lead.marketing_opt_in_at:
        tags.append(OPT_IN_TAG)
    client.add_tags(contact_id, tags)
    # The opportunity link doubles as "already delivered once", so a retry after a
    # later failure doesn't post the note twice.
    earlier = _link(event.tenant_id, CrmLink.Kind.LEAD_OPPORTUNITY, lead.pk)
    if earlier is None:
        if support:
            title = "Support request (Soteria Forge website)"
            details = [
                f"Company: {lead.company}" if lead.company else "",
                f"Topic: {lead.interest}" if lead.interest else "",
                lead.message,
            ]
        else:
            title = "Talk to us (Soteria Forge storefront)"
            details = [
                f"Team size: {lead.team_size}" if lead.team_size else "",
                f"Interested in: {lead.interest}" if lead.interest else "",
                lead.message,
            ]
        client.add_note(contact_id, title + "\n\n" + "\n".join(d for d in details if d))
        _remember(event.tenant_id, CrmLink.Kind.LEAD_OPPORTUNITY, lead.pk, "")

    # Support requests are a contact, a tag and a note, never a sales deal.
    pipeline = None if support else _pipeline("SALES")
    if pipeline is None:
        return
    size = f" ({lead.team_size})" if lead.team_size else ""
    opportunity_id = client.upsert_opportunity(
        contact_id=contact_id,
        pipeline_id=pipeline[0],
        stage_id=pipeline[1],
        name=f"{lead.company}{size}",
        opportunity_id=earlier.remote_id if earlier else "",
    )
    _remember(event.tenant_id, CrmLink.Kind.LEAD_OPPORTUNITY, lead.pk, opportunity_id)


def send_contact_delete(client: Client, event: CrmEvent) -> None:
    client.delete_contact(event.ref["contact"])


HANDLERS = {
    CrmEvent.Kind.REGISTRATION: send_registration,
    CrmEvent.Kind.LEAD: send_lead,
    CrmEvent.Kind.CONTACT_DELETE: send_contact_delete,
}
