"""Training matrix: positions, the courses each position requires, and who holds them.

A tenant admin ticks cells in a positions x courses matrix (`PositionRequirement`).
Giving an employee a position (`PositionAssignment`) queues one `TrainingAssignment`
per requirement; `services.sync_member` turns each into a normal `learning.Enrollment`
on its unlock date. The daily `run_training_matrix` command unlocks scheduled
training and sends due, overdue and refresher reminders (`TrainingNotice` stops
the same reminder going out twice).
"""

import uuid

from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower


class PositionKind(models.TextChoices):
    POSITION = "position", "Position"
    DUTY = "duty", "Duty add-on"


class Position(models.Model):
    """A job in the tenant's organization (Forklift Operator, Shift Supervisor...)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=40, blank=True, default="")
    description = models.CharField(max_length=500, blank=True, default="")
    active = models.BooleanField(default=True)
    # A job someone is hired into, or a duty add-on worn on top of it (first aid
    # responder, crane operator). Both are positions; the kind only groups them.
    kind = models.CharField(max_length=10, choices=PositionKind, default=PositionKind.POSITION)
    # Set when the position came from a training module's position template
    # (apps/workforce/templates.py): which module and template, the module version
    # applied, and the template's course keys at that time (to spot new ones later).
    template_module = models.CharField(max_length=80, blank=True, default="")
    template_key = models.CharField(max_length=80, blank=True, default="")
    template_version = models.CharField(max_length=40, blank=True, default="")
    template_courses = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(Lower("name"), "tenant", name="position_name_unique"),
        ]

    def __str__(self) -> str:
        return self.name


class PositionRequirement(models.Model):
    """One ticked cell of the matrix: `position` requires `course`.

    Dates count from the day the employee starts in the position:
    the course unlocks `start_offset_days` after it, and is due
    `due_within_days` after unlocking (no due date when empty).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    position = models.ForeignKey(Position, on_delete=models.CASCADE, related_name="requirements")
    course = models.ForeignKey("learning.Course", on_delete=models.PROTECT, related_name="+")
    onboarding = models.BooleanField(default=False)
    start_offset_days = models.PositiveSmallIntegerField(default=0)
    due_within_days = models.PositiveSmallIntegerField(null=True, blank=True)
    # Certification lasts this long after completion; then a refresher is due.
    refresher_months = models.PositiveSmallIntegerField(null=True, blank=True)
    # Why the course is required (an OSHA standard), from the position template.
    cite = models.CharField(max_length=300, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["position", "course"], name="position_course_unique"),
        ]

    def __str__(self) -> str:
        return f"{self.position_id} requires {self.course_id}"


class PendingRequirement(models.Model):
    """A template requirement the tenant has no course for yet.

    `reason` says why: `planned` (Soteria is still building the course), `missing`
    (it is in the library but not in this tenant yet), `tenant` (the tenant's own
    course, e.g. site orientation) or `external` (an outside class such as CPR).
    It becomes a `PositionRequirement` once the course arrives
    (`templates.resolve_pending`) or a tenant admin links a course of their own.
    """

    class Reason(models.TextChoices):
        PLANNED = "planned", "Coming soon"
        MISSING = "missing", "Not in your library yet"
        TENANT = "tenant", "Your own course"
        EXTERNAL = "external", "Outside training"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    position = models.ForeignKey(Position, on_delete=models.CASCADE, related_name="pending")
    course_key = models.CharField(max_length=200)
    title = models.CharField(max_length=300)
    reason = models.CharField(max_length=10, choices=Reason)
    onboarding = models.BooleanField(default=False)
    start_offset_days = models.PositiveSmallIntegerField(default=0)
    due_within_days = models.PositiveSmallIntegerField(null=True, blank=True)
    refresher_months = models.PositiveSmallIntegerField(null=True, blank=True)
    cite = models.CharField(max_length=300, blank=True, default="")
    note = models.CharField(max_length=500, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["title"]
        constraints = [
            models.UniqueConstraint(
                fields=["position", "course_key"], name="pending_position_course_unique"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.position_id} will require {self.course_key}"


class NoticeRoute(models.TextChoices):
    # The employee if they have an email, otherwise their supervisor.
    AUTO = "auto"
    EMPLOYEE = "employee"
    # No company email (or the tenant prefers it): every notice goes to the supervisor.
    SUPERVISOR = "supervisor"
    BOTH = "both"


class EmployeeProfile(models.Model):
    """Workforce details for a member: who they report to, when they were hired, and
    where their training notices go."""

    member = models.OneToOneField(
        "accounts.Member", on_delete=models.CASCADE, primary_key=True, related_name="+"
    )
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    supervisor = models.ForeignKey(
        "accounts.Member", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    hire_date = models.DateField(null=True, blank=True)
    notify_route = models.CharField(max_length=12, choices=NoticeRoute, default=NoticeRoute.AUTO)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"profile of {self.member_id}"


class PositionAssignment(models.Model):
    """`member` holds `position` from `starts_on` (may be in the future) until `ends_on`."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    member = models.ForeignKey("accounts.Member", on_delete=models.CASCADE, related_name="+")
    position = models.ForeignKey(Position, on_delete=models.PROTECT, related_name="holders")
    starts_on = models.DateField()
    ends_on = models.DateField(null=True, blank=True)
    assigned_by = models.ForeignKey(
        "accounts.Member", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_on"]
        constraints = [
            models.UniqueConstraint(
                fields=["member", "position"],
                condition=Q(ends_on__isnull=True),
                name="one_open_assignment_per_position",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.member_id} as {self.position_id} from {self.starts_on}"


class TrainingAssignment(models.Model):
    """One required course for one employee, from one position requirement."""

    class Status(models.TextChoices):
        # Waiting for its unlock date (or for the course to be published).
        SCHEDULED = "scheduled"
        # Enrolled; completion is read from the enrollment.
        ACTIVE = "active"
        # The requirement or position went away after the employee started the course.
        NOT_REQUIRED = "not_required"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    member = models.ForeignKey("accounts.Member", on_delete=models.CASCADE, related_name="+")
    course = models.ForeignKey("learning.Course", on_delete=models.PROTECT, related_name="+")
    position_assignment = models.ForeignKey(
        PositionAssignment, on_delete=models.CASCADE, related_name="training"
    )
    requirement = models.ForeignKey(
        PositionRequirement, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    onboarding = models.BooleanField(default=False)
    available_on = models.DateField()
    due_on = models.DateField(null=True, blank=True)
    refresher_months = models.PositiveSmallIntegerField(null=True, blank=True)
    # Set when a finished course is reopened for its refresher: the retake is due by the
    # old certification's expiry. Takes over from `due_on` while the retake is open.
    refresher_due_on = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status, default=Status.SCHEDULED)
    enrollment = models.ForeignKey(
        "learning.Enrollment", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # True when the matrix created the enrollment (so it may remove it if never started).
    created_enrollment = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["available_on"]
        constraints = [
            models.UniqueConstraint(
                fields=["position_assignment", "course"], name="training_assignment_unique"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.member_id}: {self.course_id} ({self.status})"

    @property
    def effective_due_on(self):
        return self.refresher_due_on or self.due_on


class NotifyPolicy(models.TextChoices):
    ALWAYS = "always"
    OVERDUE = "overdue"
    NEVER = "never"


class MatrixSettings(models.Model):
    """Per-tenant reminder rules."""

    tenant = models.OneToOneField("tenants.Tenant", on_delete=models.CASCADE, primary_key=True)
    notify_employee = models.BooleanField(default=True)
    # When the supervisor is copied (see EmployeeProfile.notify_route for no-email staff).
    notify_supervisor = models.CharField(
        max_length=10, choices=NotifyPolicy, default=NotifyPolicy.OVERDUE
    )
    admin_digest = models.BooleanField(default=True)
    remind_days_before = models.JSONField(default=list, blank=True)  # e.g. [7, 1]
    updated_at = models.DateTimeField(auto_now=True)

    DEFAULT_REMIND_DAYS = (7, 1)

    def __str__(self) -> str:
        return f"matrix settings for {self.tenant_id}"

    def remind_days(self) -> list[int]:
        days = self.remind_days_before or list(self.DEFAULT_REMIND_DAYS)
        return sorted({int(d) for d in days if 0 < int(d) <= 90}, reverse=True)


class TrainingNotice(models.Model):
    """A reminder that was sent; `key` is unique so each goes out once."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    recipient = models.ForeignKey("accounts.Member", on_delete=models.CASCADE, related_name="+")
    kind = models.CharField(max_length=20)
    key = models.CharField(max_length=200, unique=True)
    sent_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.key
