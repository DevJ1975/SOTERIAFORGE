"""Public programs: open-enrollment classes and webinars (OSHA 10, OSHA 30, ...).

They are not any customer tenant's. They live in the platform's public tenant
(`PUBLIC_TENANT_ID`), which superadmins run, so tenant RLS still guards every row.
Individuals and companies sign up from the storefront landing page:

    Program (OSHA 30 Construction)
      └─ Offering (the March cohort): a gamification Cohort + an engage Classroom
           ├─ LiveClass (scheduled live sessions, joined through the classroom)
           └─ Registration (one individual, or one company buying N seats)
                └─ Seat (a learner in the cohort: enrolled in the program's courses)
"""

import uuid

from django.core.validators import MinValueValidator, RegexValidator
from django.db import models

program_slug = RegexValidator(r"^[a-z0-9](?:[a-z0-9-]{0,78}[a-z0-9])?$", "Invalid slug.")


class Program(models.Model):
    class Kind(models.TextChoices):
        COURSE = "course"  # multi-day class, e.g. OSHA 10 / OSHA 30
        WEBINAR = "webinar"  # a single live session

    class Status(models.TextChoices):
        DRAFT = "draft"
        PUBLISHED = "published"
        ARCHIVED = "archived"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    slug = models.CharField(max_length=80, validators=[program_slug])
    title = models.CharField(max_length=200)
    kind = models.CharField(max_length=10, choices=Kind, default=Kind.COURSE)
    summary = models.CharField(max_length=500, blank=True, default="")
    description = models.TextField(max_length=10_000, blank=True, default="")
    # Contact hours, as OSHA Outreach classes are named for them.
    hours = models.PositiveSmallIntegerField(null=True, blank=True)
    # Shown on the landing page; payment is collected outside Forge for now.
    price_cents = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=10, choices=Status, default=Status.DRAFT)
    courses = models.ManyToManyField(
        "learning.Course", through="ProgramCourse", related_name="+", blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "slug"], name="program_slug_unique"),
        ]

    def __str__(self) -> str:
        return self.title


class ProgramCourse(models.Model):
    """A course (module) every learner in the program's cohorts is enrolled in."""

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    program = models.ForeignKey(Program, on_delete=models.CASCADE, related_name="program_courses")
    course = models.ForeignKey("learning.Course", on_delete=models.PROTECT, related_name="+")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(fields=["program", "course"], name="program_course_unique"),
        ]

    def __str__(self) -> str:
        return f"{self.program_id} / {self.course_id}"


class Offering(models.Model):
    """One scheduled run of a program: the cohort people sign up for."""

    class Status(models.TextChoices):
        OPEN = "open"  # taking registrations
        CLOSED = "closed"  # full or past its deadline; runs as planned
        CANCELLED = "cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    program = models.ForeignKey(Program, on_delete=models.CASCADE, related_name="offerings")
    name = models.CharField(max_length=120)
    starts_on = models.DateField()
    ends_on = models.DateField(null=True, blank=True)
    # IANA zone the live classes are announced in.
    timezone = models.CharField(max_length=64, default="America/New_York")
    # Seats across all registrations; null means no limit.
    capacity = models.PositiveIntegerField(null=True, blank=True)
    registration_closes_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.OPEN)
    # Created with the offering: the cohort gates the classroom to registered learners.
    cohort = models.OneToOneField(
        "gamification.Cohort", on_delete=models.PROTECT, related_name="offering"
    )
    classroom = models.OneToOneField(
        "engage.Classroom", on_delete=models.PROTECT, related_name="offering"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_on", "name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_on__isnull=True)
                | models.Q(ends_on__gte=models.F("starts_on")),
                name="offering_dates_ordered",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.program} — {self.name}"


class LiveClass(models.Model):
    """A scheduled live session of an offering, held in its classroom."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    offering = models.ForeignKey(Offering, on_delete=models.CASCADE, related_name="live_classes")
    title = models.CharField(max_length=200)
    description = models.CharField(max_length=2000, blank=True, default="")
    starts_at = models.DateTimeField()
    duration_minutes = models.PositiveSmallIntegerField(
        default=60, validators=[MinValueValidator(5)]
    )

    class Meta:
        ordering = ["starts_at"]

    def __str__(self) -> str:
        return self.title


class Registration(models.Model):
    class Kind(models.TextChoices):
        INDIVIDUAL = "individual"
        COMPANY = "company"

    class Status(models.TextChoices):
        CONFIRMED = "confirmed"
        CANCELLED = "cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    offering = models.ForeignKey(Offering, on_delete=models.PROTECT, related_name="registrations")
    kind = models.CharField(max_length=10, choices=Kind)
    # The person who signed up: the learner, or the company's coordinator.
    contact = models.ForeignKey("accounts.Member", on_delete=models.PROTECT, related_name="+")
    company_name = models.CharField(max_length=200, blank=True, default="")
    phone = models.CharField(max_length=40, blank=True, default="")
    seats = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    # Company registrations get their own crew, so their people huddle together.
    crew = models.ForeignKey("gamification.Crew", on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=10, choices=Status, default=Status.CONFIRMED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["offering", "contact"], name="registration_once_per_contact"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.company_name or self.contact_id} → {self.offering_id}"


class Seat(models.Model):
    """One learner holding a place in an offering, through a registration."""

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    offering = models.ForeignKey(Offering, on_delete=models.PROTECT, related_name="seats")
    registration = models.ForeignKey(
        Registration, on_delete=models.CASCADE, related_name="held_seats"
    )
    member = models.ForeignKey("accounts.Member", on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(fields=["offering", "member"], name="seat_once_per_offering"),
        ]

    def __str__(self) -> str:
        return f"{self.member_id} in {self.offering_id}"


class SeatInvite(models.Model):
    """A coordinator's offer of a seat to someone who already has an academy account.

    They're seated only once they accept, so nobody is put in a class (and shared with
    a company's crew) without saying yes. A pending invite holds the seat.
    """

    class Status(models.TextChoices):
        PENDING = "pending"
        ACCEPTED = "accepted"
        DECLINED = "declined"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    registration = models.ForeignKey(
        Registration, on_delete=models.CASCADE, related_name="seat_invites"
    )
    member = models.ForeignKey("accounts.Member", on_delete=models.CASCADE, related_name="+")
    status = models.CharField(max_length=10, choices=Status, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["registration", "member"], name="seat_invite_once_per_registration"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.member_id} invited to {self.registration_id}"
