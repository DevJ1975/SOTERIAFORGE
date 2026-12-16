"""Support tickets that learners open from the learner portal.

Every ticket number starts with the learner's tenant number (the 6-digit Tenant ID,
`Tenant.identity_number`), then a per-tenant counter: `482917-000012`. Tickets, their
messages and the counter are tenant-owned rows under row-level security.
"""

import uuid

from django.db import models, transaction

from apps.accounts.models import Member
from apps.tenants.models import Tenant


class Status(models.TextChoices):
    OPEN = "open", "Open"
    IN_PROGRESS = "in_progress", "Working on it"
    WAITING = "waiting", "Waiting on you"
    RESOLVED = "resolved", "Resolved"
    CLOSED = "closed", "Closed"


# Statuses where nobody owes anything: they leave the "open" lists.
DONE = frozenset({Status.RESOLVED, Status.CLOSED})


class Category(models.TextChoices):
    SIGNING_IN = "signing_in", "Signing in"
    LESSON = "lesson", "A lesson or the simulator"
    APP = "app", "iPhone or iPad app"
    LIVE_CLASS = "live_class", "Live class or Zoom"
    CERTIFICATES = "certificates", "Reports or certificates"
    # Filed by the "Report a problem" button, which captures where the learner was.
    PROBLEM = "problem", "Problem on a page"
    OTHER = "other", "Something else"


class ProblemReason(models.TextChoices):
    """The one-tap reasons on the Report a problem sheet.

    Kept to a handful of picture buttons on purpose: many learners read little, so the
    reason has to be something they can point at, not something they have to write.
    """

    WRONG_ANSWER = "wrong_answer", "The answer is wrong"
    WORDS = "words", "Words are wrong or hard to read"
    MEDIA = "media", "Video or sound won't play"
    STUCK = "stuck", "Stuck: can't go on"
    BROKEN = "broken", "The page looks broken"
    OTHER = "other", "Something else"


class Priority(models.TextChoices):
    NORMAL = "normal", "Normal"
    HIGH = "high", "It stops my work"


class TicketCounter(models.Model):
    """The last ticket sequence handed out in a tenant (locked while numbering)."""

    tenant = models.OneToOneField(
        Tenant, on_delete=models.CASCADE, primary_key=True, related_name="+"
    )
    last = models.PositiveIntegerField(default=0)

    def __str__(self) -> str:
        return f"{self.tenant_id}: {self.last}"


def tenant_prefix(tenant: Tenant) -> str:
    """The tenant number every ticket starts with (the slug for a tenant without one)."""
    return tenant.identity_number or tenant.pk


def next_number(tenant: Tenant) -> tuple[int, str]:
    """(sequence, ticket number) for a new ticket. Call inside a transaction."""
    assert transaction.get_connection().in_atomic_block
    counter, _ = TicketCounter.objects.select_for_update().get_or_create(tenant=tenant)
    counter.last += 1
    counter.save(update_fields=["last"])
    return counter.last, f"{tenant_prefix(tenant)}-{counter.last:06d}"


class Ticket(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="+")
    # `<tenant number>-<sequence>`, e.g. 482917-000012. Never reused.
    number = models.CharField(max_length=80, unique=True)
    sequence = models.PositiveIntegerField()
    requester = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="+")
    subject = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=Category, default=Category.OTHER)
    priority = models.CharField(max_length=10, choices=Priority, default=Priority.NORMAL)
    status = models.CharField(max_length=20, choices=Status, default=Status.OPEN)
    # Where the learner was: the browser or app they wrote from (helps reproduce).
    device = models.CharField(max_length=300, blank=True, default="")
    # Problem reports only (category "problem"): the reason tapped, and where the
    # learner was when they tapped it (page, course, lesson, slide, question, content
    # version, screen size...). See views.ProblemView for the keys. This is what lets
    # support jump straight to the spot instead of asking "which lesson was it?".
    reason = models.CharField(max_length=20, choices=ProblemReason, blank=True, default="")
    context = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # Newest message by anyone (sorts the lists).
    last_activity_at = models.DateTimeField()
    # Newest message from support staff, and when the requester last opened the
    # ticket: a staff reply after that is "new" for the learner.
    last_staff_reply_at = models.DateTimeField(null=True, blank=True)
    requester_read_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-last_activity_at"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "sequence"], name="support_ticket_seq")
        ]
        indexes = [
            models.Index(fields=["tenant", "status", "-last_activity_at"], name="support_inbox"),
            models.Index(fields=["requester", "-last_activity_at"], name="support_mine"),
        ]

    def __str__(self) -> str:
        return f"{self.number} {self.subject}"

    @property
    def unread(self) -> bool:
        return self.last_staff_reply_at is not None and (
            self.requester_read_at is None or self.last_staff_reply_at > self.requester_read_at
        )


class TicketMessage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="+")
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="messages")
    # Null once the author's account is gone; `author_name` keeps the thread readable.
    author = models.ForeignKey(
        Member, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    author_name = models.CharField(max_length=200)
    # True for a reply from support staff (a tenant admin or Soteria Forge).
    staff = models.BooleanField(default=False)
    body = models.TextField(max_length=5000)
    # A status change made with this message, e.g. "resolved" (blank if none).
    status_change = models.CharField(max_length=20, choices=Status, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.author_name}: {self.body[:40]}"
