"""Running public programs: offerings, sign-ups and seats.

Callers run inside a transaction with RLS scoped to the public tenant. Errors are DRF
exceptions so the views can return them as they are.
"""

import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts import services as member_services
from apps.accounts.models import Member, Role
from apps.audit.models import record
from apps.crm import events as crm_events
from apps.engage.models import Classroom
from apps.gamification.models import Cohort, Crew, CrewMembership, Section
from apps.learning.models import Enrollment
from apps.tenants.library import PUBLIC_TENANT_ID
from apps.tenants.models import Tenant

from .models import Offering, Program, Registration, Seat, SeatInvite

log = logging.getLogger(__name__)

OPEN_CREW = "Open enrollment"
SECTION = "Main"


def public_tenant() -> Tenant:
    return Tenant.objects.get(pk=PUBLIC_TENANT_ID)


def _free_name(model, field: str, base: str, **scope) -> str:
    """`base`, or `base (2)`, `base (3)`... whichever is free within `scope`."""
    base = base[:110]
    name, n = base, 2
    while model.objects.filter(**scope, **{field: name}).exists():
        name, n = f"{base} ({n})", n + 1
    return name


# --- offerings ---------------------------------------------------------------
def create_offering(actor: Member, program: Program, **fields) -> Offering:
    """A new run of `program`, with its cohort, roster section and classroom."""
    tenant = program.tenant
    cohort = Cohort.objects.create(
        tenant=tenant,
        name=_free_name(Cohort, "name", f"{program.title} — {fields['name']}", tenant=tenant),
        starts_on=fields["starts_on"],
        ends_on=fields.get("ends_on"),
        created_by=actor,
    )
    Section.objects.create(tenant=tenant, cohort=cohort, name=SECTION)
    classroom = Classroom.objects.create(
        tenant=tenant,
        created_by=actor,
        title=f"{program.title} — {fields['name']}"[:120],
        cohort=cohort,
    )
    offering = Offering.objects.create(
        tenant=tenant, program=program, cohort=cohort, classroom=classroom, **fields
    )
    record(action="program.offering.created", actor=actor, tenant=tenant, target=offering)
    return offering


def seats_taken(offering: Offering) -> int:
    return (
        offering.registrations.filter(status=Registration.Status.CONFIRMED).aggregate(
            n=Sum("seats")
        )["n"]
        or 0
    )


def seats_left(offering: Offering) -> int | None:
    if offering.capacity is None:
        return None
    return max(offering.capacity - seats_taken(offering), 0)


def registration_open(offering: Offering) -> bool:
    if offering.status != Offering.Status.OPEN:
        return False
    if offering.program.status != Program.Status.PUBLISHED:
        return False
    closes = offering.registration_closes_at
    return closes is None or closes > timezone.now()


def _crew(offering: Offering, name: str, *, shared: bool) -> Crew:
    section = Section.objects.get(cohort=offering.cohort, name=SECTION)
    if shared:
        crew, _ = Crew.objects.get_or_create(
            tenant=offering.tenant,
            cohort=offering.cohort,
            name=name,
            defaults={"section": section},
        )
        return crew
    return Crew.objects.create(
        tenant=offering.tenant,
        cohort=offering.cohort,
        section=section,
        name=_free_name(Crew, "name", name, cohort=offering.cohort),
    )


# --- registration ------------------------------------------------------------
def register(
    offering: Offering,
    contact: Member,
    *,
    kind: str,
    company_name: str = "",
    phone: str = "",
    seats: int = 1,
    attending: bool = True,
) -> Registration:
    """Sign `contact` (or their company) up for `offering`.

    An individual takes one seat themselves. A company reserves `seats` places that
    its coordinator fills with employees (`add_attendee`); `attending` also seats the
    coordinator.
    """
    offering = Offering.objects.select_for_update().select_related("program").get(pk=offering.pk)
    if not registration_open(offering):
        raise ValidationError("Registration for this class is closed.")
    if kind == Registration.Kind.INDIVIDUAL:
        seats, attending = 1, True
    elif not company_name.strip():
        raise ValidationError({"companyName": ["Enter the company's name."]})
    left = seats_left(offering)
    if left is not None and seats > left:
        raise ValidationError(
            {"seats": [f"Only {left} seat{'s' if left != 1 else ''} left in this class."]}
        )
    if Registration.objects.filter(offering=offering, contact=contact).exists():
        raise ValidationError("You're already registered for this class.")
    crew = (
        _crew(offering, OPEN_CREW, shared=True)
        if kind == Registration.Kind.INDIVIDUAL
        else _crew(offering, company_name.strip(), shared=False)
    )
    registration = Registration.objects.create(
        tenant=offering.tenant,
        offering=offering,
        kind=kind,
        contact=contact,
        company_name=company_name.strip(),
        phone=phone.strip(),
        seats=seats,
        crew=crew,
    )
    record(
        action="program.registered",
        actor=contact,
        tenant=offering.tenant,
        target=registration,
        kind=kind,
        seats=seats,
    )
    crm_events.registration_created(registration)
    if attending:
        seat(registration, contact)
    return registration


def add_seats(
    registration: Registration, seats: int, *, company_name: str = "", phone: str = ""
) -> int:
    """The registration's contact bought `seats` more places in the same class.

    A confirmed registration grows by `seats`; a cancelled one (refunded earlier) is
    reopened with `seats` places and an individual is seated again. An individual
    registration that ends up with more than one place becomes a company registration,
    so its contact can fill the extra places from the portal; its people stay in the
    class's open crew. Returns the places actually added.
    """
    registration = (
        Registration.objects.select_for_update().select_related("contact").get(pk=registration.pk)
    )
    offering = (
        Offering.objects.select_for_update()
        .select_related("program")
        .get(pk=registration.offering_id)
    )
    if not registration_open(offering):
        raise ValidationError("Registration for this class is closed.")
    left = seats_left(offering)
    if left is not None and seats > left:
        raise ValidationError(
            {"seats": [f"Only {left} seat{'s' if left != 1 else ''} left in this class."]}
        )
    reopening = registration.status == Registration.Status.CANCELLED
    was_individual = registration.kind == Registration.Kind.INDIVIDUAL
    if reopening:
        registration.status = Registration.Status.CONFIRMED
        registration.seats = seats
    else:
        registration.seats += seats
    if was_individual and registration.seats > 1:
        registration.kind = Registration.Kind.COMPANY
        registration.company_name = (
            company_name.strip()
            or registration.company_name
            or f"{registration.contact.label}'s team"
        )[:200]
    if phone.strip() and not registration.phone:
        registration.phone = phone.strip()
    registration.save()
    record(
        action="program.registration.reopened" if reopening else "program.registration.seats_added",
        actor=registration.contact,
        tenant=registration.tenant,
        target=registration,
        seats=seats,
    )
    if reopening and was_individual:
        seat(registration, registration.contact)
    return seats


def remove_seats(registration: Registration, seats: int) -> int:
    """Take back `seats` places (a refunded top-up). Places already filled stay: the
    registration never shrinks below the seats in use. Returns places still owed back
    because they were in use (0 when all of them came back)."""
    registration = Registration.objects.select_for_update().get(pk=registration.pk)
    floor = max(seats_used(registration), 1)
    target = max(registration.seats - seats, floor)
    shortfall = max(floor - (registration.seats - seats), 0)
    registration.seats = target
    registration.save(update_fields=["seats"])
    record(
        action="program.registration.seats_removed",
        actor=None,
        tenant=registration.tenant,
        target=registration,
        seats=seats,
        kept_in_use=shortfall,
    )
    return shortfall


def seats_used(registration: Registration) -> int:
    """Seats filled in a registration, counting invites still waiting for an answer."""
    return (
        Seat.objects.filter(registration=registration).count()
        + SeatInvite.objects.filter(
            registration=registration, status=SeatInvite.Status.PENDING
        ).count()
    )


def seat(registration: Registration, member: Member) -> Seat:
    """Put `member` in the registration's cohort and enroll them in the program's courses."""
    if seats_used(registration) >= registration.seats:
        raise ValidationError("Every seat in this registration is filled.")
    offering = registration.offering
    try:
        with transaction.atomic():
            taken = Seat.objects.create(
                tenant=offering.tenant,
                offering=offering,
                registration=registration,
                member=member,
            )
            CrewMembership.objects.create(
                tenant=offering.tenant,
                cohort=offering.cohort,
                crew=registration.crew,
                member=member,
            )
    except IntegrityError as exc:
        raise ValidationError(f"{member.label} already has a seat in this class.") from exc
    enroll(offering.program, [member], assigned_by=registration.contact)
    record(
        action="program.seat.added",
        actor=registration.contact,
        tenant=offering.tenant,
        target=member,
        offering=str(offering.pk),
    )
    return taken


def enroll(program: Program, members, *, assigned_by: Member | None = None) -> None:
    """Enroll `members` in every course of `program` (no-op where already enrolled)."""
    courses = [pc.course for pc in program.program_courses.select_related("course")]
    for member in members:
        for course in courses:
            Enrollment.objects.get_or_create(
                tenant=program.tenant,
                course=course,
                member=member,
                defaults={"assigned_by": assigned_by},
            )


def sync_program_enrollments(program: Program) -> None:
    """After the program's courses change: enroll everyone already holding a seat."""
    seated = Member.objects.filter(
        pk__in=Seat.objects.filter(offering__program=program).values("member_id")
    )
    enroll(program, seated)


def add_attendee(
    coordinator: Member,
    registration: Registration,
    *,
    display_name: str,
    email: str = "",
    username: str = "",
    pin: str | None = None,
) -> dict:
    """A company coordinator seats one employee.

    With an email the employee is emailed an invite to set a password and is seated
    straight away. If that email already has an academy account, they're asked
    instead (`SeatInvite`) and seated only once they accept. Without an email they
    get a username and 4-digit PIN, returned here for the coordinator to hand over.
    The coordinator never sees an invite link.
    """
    if registration.contact_id != coordinator.pk:
        raise PermissionDenied("Only the person who registered can add attendees.")
    if registration.kind != Registration.Kind.COMPANY:
        raise ValidationError("Only company registrations have attendees to add.")
    if registration.status != Registration.Status.CONFIRMED:
        raise ValidationError("This registration was cancelled.")
    if seats_used(registration) >= registration.seats:
        raise ValidationError("Every seat in this registration is filled.")
    tenant = registration.tenant
    result: dict = {}
    if email:
        member = Member.objects.filter(tenant=tenant, email__iexact=email).first()
        if member is not None and member.pk != coordinator.pk:
            result["member"] = member
            result["pendingConsent"] = True
            _invite_existing(coordinator, registration, member)
            return result
        if member is None:
            member, raw = member_services.invite(
                coordinator, tenant, email=email, role=Role.LEARNER, display_name=display_name
            )
            transaction.on_commit(lambda: member_services.send_invite(member, raw))
            # The link goes only to the attendee's inbox. Handing it to the
            # coordinator would let them set the password on someone else's email.
            result["invited"] = True
    else:
        member, raw_pin = member_services.add_pin_member(
            coordinator, tenant, display_name=display_name, username=username, pin=pin
        )
        result["pin"] = raw_pin
    seat(registration, member)
    result["member"] = member
    return result


def _invite_existing(coordinator: Member, registration: Registration, member: Member) -> None:
    offering = registration.offering
    if Seat.objects.filter(offering=offering, member=member).exists():
        raise ValidationError(f"{member.label} already has a seat in this class.")
    invite, created = SeatInvite.objects.get_or_create(
        tenant=registration.tenant, registration=registration, member=member
    )
    if not created:
        if invite.status == SeatInvite.Status.PENDING:
            raise ValidationError(f"{member.label} hasn't answered your invite yet.")
        invite.status, invite.responded_at = SeatInvite.Status.PENDING, None
        invite.save(update_fields=["status", "responded_at"])
    record(
        action="program.seat.invited",
        actor=coordinator,
        tenant=registration.tenant,
        target=member,
        offering=str(offering.pk),
    )
    transaction.on_commit(lambda: _send_seat_invite(invite))


def _send_seat_invite(invite: SeatInvite) -> None:
    """Tell an existing academy learner a company wants to seat them; failures are logged."""
    member, registration = invite.member, invite.registration
    if not member.email:
        return
    try:
        send_mail(
            f"{registration.company_name} added you to a Soteria Forge class",
            (
                f"Hi {member.label},\n\n{registration.company_name} wants to give you a seat "
                f"in {registration.offering.program.title} ({registration.offering.name}).\n\n"
                "Sign in to Soteria Forge to accept or decline. You won't be added "
                "unless you accept.\n"
            ),
            settings.DEFAULT_FROM_EMAIL,
            [member.email],
            fail_silently=False,
        )
    except Exception:
        log.exception("Could not send seat invite email")


def respond_to_invite(member: Member, invite: SeatInvite, *, accept: bool) -> Seat | None:
    """The invited learner says yes (and takes the seat) or no."""
    if invite.member_id != member.pk:
        raise PermissionDenied("This invite isn't yours.")
    if invite.status != SeatInvite.Status.PENDING:
        raise ValidationError("You've already answered this invite.")
    registration = (
        Registration.objects.select_for_update()
        .select_related("offering__program", "crew")
        .get(pk=invite.registration_id)
    )
    invite.status = SeatInvite.Status.ACCEPTED if accept else SeatInvite.Status.DECLINED
    invite.responded_at = timezone.now()
    invite.save(update_fields=["status", "responded_at"])
    record(
        action="program.seat.invite.accepted" if accept else "program.seat.invite.declined",
        actor=member,
        tenant=registration.tenant,
        target=invite,
    )
    if not accept:
        return None
    if registration.status != Registration.Status.CONFIRMED:
        raise ValidationError("This registration was cancelled.")
    return seat(registration, member)
