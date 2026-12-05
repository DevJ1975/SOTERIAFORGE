"""Sales leads and the GoHighLevel sync outbox.

Only the public academy tenant syncs: its sign-ups, program registrations and storefront
leads. Employer tenants' learners never leave Forge. Rows live in the academy tenant so
row-level security covers them like any other tenant-owned table.
"""

import uuid

from django.db import models


class Lead(models.Model):
    """Someone who asked about Forge on the storefront's "Talk to us" form."""

    class TeamSize(models.TextChoices):
        UP_TO_10 = "1-10"
        UP_TO_50 = "11-50"
        UP_TO_200 = "51-200"
        UP_TO_1000 = "201-1000"
        OVER_1000 = "1000+"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    name = models.CharField(max_length=200)
    email = models.EmailField()
    company = models.CharField(max_length=200)
    phone = models.CharField(max_length=40, blank=True, default="")
    team_size = models.CharField(max_length=10, choices=TeamSize, blank=True, default="")
    message = models.CharField(max_length=2000, blank=True, default="")
    # Free text from the page that sent them, e.g. the course they were looking at.
    interest = models.CharField(max_length=200, blank=True, default="")
    marketing_opt_in_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.name} ({self.company})"


class CrmEvent(models.Model):
    """Transactional outbox for GoHighLevel, drained by `manage.py forward_crm`.

    `ref` holds ids only, never personal data: the forwarder reads the current row
    when it sends, so an erasure in between is respected and delivered rows keep
    nothing worth erasing.
    """

    class Kind(models.TextChoices):
        REGISTRATION = "registration"
        LEAD = "lead"
        CONTACT_DELETE = "contact.delete"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    event_key = models.CharField(max_length=200)
    kind = models.CharField(max_length=20, choices=Kind)
    ref = models.JSONField(default=dict)
    attempts = models.PositiveIntegerField(default=0)
    next_attempt_at = models.DateTimeField()
    delivered_at = models.DateTimeField(null=True, blank=True)
    # Set instead of delivered_at when there is nothing left to send (e.g. erased).
    skipped = models.BooleanField(default=False)
    last_error = models.CharField(max_length=200, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "event_key"], name="crm_event_once")
        ]
        indexes = [models.Index(fields=["delivered_at", "next_attempt_at"])]

    def __str__(self) -> str:
        return self.event_key


class CrmLink(models.Model):
    """A Forge row and the GoHighLevel record it became (contact or opportunity)."""

    class Kind(models.TextChoices):
        MEMBER_CONTACT = "member.contact"
        LEAD_CONTACT = "lead.contact"
        REGISTRATION_OPPORTUNITY = "registration.opportunity"
        LEAD_OPPORTUNITY = "lead.opportunity"

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    kind = models.CharField(max_length=30, choices=Kind)
    local_id = models.CharField(max_length=64)
    remote_id = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "kind", "local_id"], name="crm_link_once")
        ]

    def __str__(self) -> str:
        return f"{self.kind} {self.local_id} -> {self.remote_id}"
