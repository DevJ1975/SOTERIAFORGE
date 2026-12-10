"""Add or update one employee from an HR feed (CSV import or SCIM).

Both feeds describe a person with the same `Person` fields; `apply` finds the member
(employee number, then email, then username), creates or updates them, and sets
supervisor and positions when the feed says so. It never touches the acting admin's
own role or status, never makes anyone a superadmin, and keeps training history:
people who leave are deactivated, not deleted.

Sign-in mode follows the data, like the Members page:
- an email: they sign in with company SSO, or a password from an invite email;
- no email: a username (the employee number by default) and a PIN, for shared
  devices. New PIN members get a generated PIN, returned once to the admin.
"""

from dataclasses import dataclass, field
from datetime import date

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts import services as member_services
from apps.accounts import tokens
from apps.accounts.models import ASSIGNABLE_ROLES, USERNAME_RE, Member, OneTimeToken, Role
from apps.audit.models import record
from apps.tenants.models import Tenant

from .models import DirectoryProfile, DirectorySettings, IdentityProvider

UNSET = object()


@dataclass
class Person:
    email: str = ""
    username: str = ""
    display_name: str = ""
    given_name: str = ""
    family_name: str = ""
    employee_number: str = ""
    department: str = ""
    title: str = ""
    role: str = ""  # empty: keep (new people get the tenant's default role)
    active: bool | None = None  # None: keep (new people are active)
    hire_date: date | None = None
    # UNSET: leave alone. None: clear. Member: set.
    supervisor: object = UNSET
    # UNSET: leave alone. Otherwise {position id: start date}.
    positions: object = UNSET
    scim_external_id: str | None = None

    @property
    def name(self) -> str:
        return (
            self.display_name
            or " ".join(p for p in (self.given_name, self.family_name) if p)
            or self.email.split("@")[0]
            or self.username
        )


@dataclass
class Outcome:
    member: Member
    created: bool = False
    changed: list[str] = field(default_factory=list)
    pin: str = ""  # a new PIN member's PIN, shown to the admin once
    invite_token: str = ""  # sent after the transaction commits


def find_member(tenant: Tenant, person: Person) -> Member | None:
    if person.employee_number:
        profile = (
            DirectoryProfile.objects.select_related("member")
            .filter(tenant=tenant, employee_number__iexact=person.employee_number)
            .first()
        )
        if profile is not None:
            return profile.member
    if person.email:
        member = Member.objects.filter(tenant=tenant, email__iexact=person.email).first()
        if member is not None:
            return member
    if person.username:
        return Member.objects.filter(tenant=tenant, username=person.username.lower()).first()
    return None


def _default_role(tenant: Tenant) -> str:
    directory = DirectorySettings.objects.filter(tenant=tenant).first()
    role = directory.default_role if directory else Role.LEARNER
    return role if role in ASSIGNABLE_ROLES else Role.LEARNER


def has_sso(tenant: Tenant) -> bool:
    return IdentityProvider.objects.filter(tenant=tenant, enabled=True).exists()


def apply(
    tenant: Tenant,
    person: Person,
    *,
    actor: Member | None,
    source: str,
    send_invite: bool = False,
    today: date | None = None,
    member: Member | None = None,
) -> Outcome:
    """Create or update the person (or `member`, when the caller already knows who it is).

    Raises ValidationError with a readable reason.
    """
    today = today or timezone.localdate()
    person.email = person.email.strip().lower()
    person.username = person.username.strip().lower()
    if person.role and person.role not in ASSIGNABLE_ROLES:
        raise ValidationError(f"Role must be one of: {', '.join(ASSIGNABLE_ROLES)}.")
    if member is None:
        member = find_member(tenant, person)
    via = {"via": source}
    if member is None:
        outcome = _create(tenant, person, actor=actor, source=source, send_invite=send_invite)
        member = outcome.member
    else:
        if member.is_superadmin:
            raise ValidationError("That person is a platform administrator.")
        outcome = Outcome(member=member)
        _update(member, person, actor=actor, outcome=outcome)
    _profile(tenant, member, person, source, outcome)
    if person.supervisor is not UNSET:
        _set_supervisor(tenant, member, person.supervisor, person.hire_date, outcome)
    elif person.hire_date:
        _set_supervisor(tenant, member, UNSET, person.hire_date, outcome)
    if person.positions is not UNSET:
        from apps.workforce import services as workforce

        workforce.set_positions(tenant, member, person.positions, actor=actor, today=today)
        workforce.sync_member(member, today=today, actor=actor)
    if outcome.changed and not outcome.created:
        record(
            action="member.directory.updated",
            actor=actor,
            tenant=tenant,
            target=member,
            fields=sorted(set(outcome.changed)),
            **via,
        )
    return outcome


def _create(
    tenant: Tenant, person: Person, *, actor: Member | None, source: str, send_invite: bool
) -> Outcome:
    if not person.email and not person.username:
        person.username = person.employee_number.lower()
    if not person.email and not person.username:
        raise ValidationError("Give an email, a username or an employee number.")
    if person.username and not USERNAME_RE.fullmatch(person.username):
        raise ValidationError(
            "Usernames are 3 to 64 lowercase letters, digits, dots, dashes or underscores."
        )
    role = person.role or _default_role(tenant)
    if not person.email and role != Role.LEARNER:
        raise ValidationError("Only learners can sign in without an email.")
    member = Member(
        tenant=tenant,
        email=person.email,
        username=person.username,
        display_name=person.name[:200],
        role=role,
    )
    outcome = Outcome(member=member, created=True)
    if person.active is False:
        member.status = Member.Status.DEACTIVATED
    elif person.email:
        # Signs in with SSO (activates them) or sets a password from the invite email.
        member.status = Member.Status.INVITED
    else:
        member.status = Member.Status.ACTIVE
        outcome.pin = member_services.generate_pin()
        member.set_pin(outcome.pin)
    try:
        with transaction.atomic():
            member.save()
    except IntegrityError as exc:
        raise ValidationError("That email or username is already taken here.") from exc
    if person.email and send_invite and member.status == Member.Status.INVITED:
        outcome.invite_token = tokens.issue_one_time(member, OneTimeToken.Purpose.INVITE)
    record(
        action="member.created", actor=actor, tenant=tenant, target=member, role=role, via=source
    )
    return outcome


def _update(member: Member, person: Person, *, actor: Member | None, outcome: Outcome) -> None:
    fields: list[str] = []
    if person.email and person.email != member.email:
        if Member.objects.filter(tenant=member.tenant, email__iexact=person.email).exists():
            raise ValidationError("Another member already has that email.")
        member.email = person.email
        fields.append("email")
    if person.username and person.username != member.username:
        if not USERNAME_RE.fullmatch(person.username):
            raise ValidationError("That username isn't valid.")
        if Member.objects.filter(tenant=member.tenant, username=person.username).exists():
            raise ValidationError("Another member already has that username.")
        member.username = person.username
        fields.append("username")
    name = person.display_name or " ".join(p for p in (person.given_name, person.family_name) if p)
    if name and name[:200] != member.display_name:
        member.display_name = name[:200]
        fields.append("display_name")
    is_self = actor is not None and actor.pk == member.pk
    if person.role and person.role != member.role and not is_self:
        if person.role != Role.LEARNER and not member.email:
            raise ValidationError("Only learners can sign in without an email.")
        member.role = person.role
        fields.append("role")
    if person.active is not None and not is_self:
        if person.active and member.status == Member.Status.DEACTIVATED:
            member.status = (
                Member.Status.ACTIVE
                if (member.password or member.pin or has_sso(member.tenant))
                else Member.Status.INVITED
            )
            fields.append("status")
        elif not person.active and member.status != Member.Status.DEACTIVATED:
            member.status = Member.Status.DEACTIVATED
            fields.append("status")
    if fields:
        try:
            with transaction.atomic():
                member.save(update_fields=[*fields, "updated_at"])
        except IntegrityError as exc:
            raise ValidationError("That email or username is already taken here.") from exc
        if "status" in fields and member.status == Member.Status.DEACTIVATED:
            tokens.revoke_all(member)
        outcome.changed.extend(fields)


def _profile(tenant: Tenant, member: Member, person: Person, source: str, outcome: Outcome) -> None:
    profile = DirectoryProfile.objects.filter(member=member).first()
    created = profile is None
    if created:
        profile = DirectoryProfile(member=member, tenant=tenant, source=source)
    before = (
        profile.employee_number,
        profile.department,
        profile.title,
        profile.given_name,
        profile.family_name,
    )
    for attr in ("employee_number", "department", "title", "given_name", "family_name"):
        value = getattr(person, attr)
        if value:
            setattr(profile, attr, value[: DirectoryProfile._meta.get_field(attr).max_length])
    if person.scim_external_id is not None:
        profile.scim_external_id = person.scim_external_id
        profile.scim_deleted_at = None
    if source in (DirectoryProfile.Source.CSV, DirectoryProfile.Source.SCIM):
        profile.source = source
    if profile.employee_number:
        clash = (
            DirectoryProfile.objects.filter(
                tenant=tenant, employee_number__iexact=profile.employee_number
            )
            .exclude(member=member)
            .exists()
        )
        if clash:
            raise ValidationError("Another member already has that employee number.")
    profile.save()
    after = (
        profile.employee_number,
        profile.department,
        profile.title,
        profile.given_name,
        profile.family_name,
    )
    if not created and before != after:
        outcome.changed.append("profile")


def _set_supervisor(tenant, member, supervisor, hire_date, outcome: Outcome) -> None:
    from apps.workforce.models import EmployeeProfile

    profile, _ = EmployeeProfile.objects.get_or_create(member=member, defaults={"tenant": tenant})
    fields = []
    if supervisor is not UNSET:
        sup_id = supervisor.pk if supervisor is not None else None
        if sup_id == member.pk:
            raise ValidationError("Someone can't be their own supervisor.")
        if profile.supervisor_id != sup_id:
            profile.supervisor_id = sup_id
            fields.append("supervisor")
    if hire_date and profile.hire_date != hire_date:
        profile.hire_date = hire_date
        fields.append("hire_date")
    if fields:
        profile.save()
        outcome.changed.extend(fields)
