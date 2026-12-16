"""The Ideas board: suggestions people post for their own company.

Anyone signed in to a tenant can post an idea (a safety improvement at their site, a
training idea, a workplace improvement, or feedback on the app), vote for ideas and
comment on them. The tenant's admins answer: they set a status, write a response,
merge duplicates and hide posts that don't belong. Every row here is tenant-owned and
under row-level security, so one company never sees another company's board.

Anonymous ideas
---------------
A person can post (or comment) anonymously. Then nobody in the app sees their name:
not their coworkers, not their company's admins, not the Soteria Forge console. We
still keep a private link to the author (`author`) so they can find the idea under
"My ideas", edit it while it's new, and get an email when its status changes. That
link is never put in an API response, an audit entry or an email to anyone else;
`author_json()` in views.py is the one place that decides what to show.
"""

import uuid

from django.db import models, transaction

from apps.accounts.models import Member
from apps.tenants.models import Tenant


class Category(models.TextChoices):
    SAFETY = "safety", "Safety at my site"
    TRAINING = "training", "Training or a course idea"
    WORKPLACE = "workplace", "Making work better"
    APP = "app", "This app"


class Status(models.TextChoices):
    NEW = "new", "New"
    UNDER_REVIEW = "under_review", "Under review"
    PLANNED = "planned", "Planned"
    DONE = "done", "Done"
    NOT_NOW = "not_now", "Not now"


# Statuses where the idea is settled: it leaves the "open" lists and can't get votes.
CLOSED = frozenset({Status.DONE, Status.NOT_NOW})


class SuggestionCounter(models.Model):
    """The last idea number handed out in a tenant (locked while numbering).

    Ideas get a short per-company number (#1, #2, ...) so people can say "see #14"
    in a meeting, and so an admin can merge one idea into another by number.
    """

    tenant = models.OneToOneField(
        Tenant, on_delete=models.CASCADE, primary_key=True, related_name="+"
    )
    last = models.PositiveIntegerField(default=0)

    def __str__(self) -> str:
        return f"{self.tenant_id}: {self.last}"


def next_number(tenant: Tenant) -> int:
    """The next idea number in a tenant. Call inside a transaction (it row-locks)."""
    assert transaction.get_connection().in_atomic_block
    counter, _ = SuggestionCounter.objects.select_for_update().get_or_create(tenant=tenant)
    counter.last += 1
    counter.save(update_fields=["last"])
    return counter.last


class Suggestion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="+")
    # Per-tenant number shown as "#12". Never reused, even after a withdrawal.
    number = models.PositiveIntegerField()

    # The private link to whoever posted it (see the module docstring). Null once the
    # account is deleted. Never shown for an anonymous idea.
    author = models.ForeignKey(
        Member, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    anonymous = models.BooleanField(default=False)
    # The name shown on the board, copied at posting time so the board reads the same
    # after a rename or a deleted account. Blank for an anonymous idea: we never store
    # a name we must not show.
    author_name = models.CharField(max_length=200, blank=True, default="")

    title = models.CharField(max_length=150)
    body = models.TextField(max_length=3000)
    category = models.CharField(max_length=20, choices=Category, default=Category.WORKPLACE)
    # Optional "where": a building, line, aisle or dock door. Mostly for safety ideas.
    location = models.CharField(max_length=120, blank=True, default="")

    status = models.CharField(max_length=20, choices=Status, default=Status.NEW)
    # The admin's public answer, shown at the top of the idea.
    response = models.TextField(max_length=3000, blank=True, default="")
    response_by = models.CharField(max_length=200, blank=True, default="")
    responded_at = models.DateTimeField(null=True, blank=True)

    # Moderation. A hidden idea disappears from the board; its author and the admins
    # still see it, with the reason. A merged idea points at the one it duplicates
    # (its votes move there) and drops off the board too.
    hidden = models.BooleanField(default=False)
    hidden_reason = models.CharField(max_length=300, blank=True, default="")
    merged_into = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="merged_from"
    )

    # Kept on the row so the board can sort by votes without counting on every load.
    # Changed only inside the same transaction as the vote rows (see views.py).
    vote_count = models.PositiveIntegerField(default=0)
    comment_count = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # Newest comment, vote-free: what "Recently active" sorts by.
    last_activity_at = models.DateTimeField()
    # When an admin last changed the status or the response, and when the author last
    # opened the idea: a change after that shows "Update" on the author's list.
    staff_updated_at = models.DateTimeField(null=True, blank=True)
    author_seen_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "number"], name="suggestion_number")
        ]
        indexes = [
            models.Index(fields=["tenant", "status", "-vote_count"], name="suggestion_board"),
            models.Index(fields=["tenant", "-last_activity_at"], name="suggestion_recent"),
            models.Index(fields=["author", "-created_at"], name="suggestion_mine"),
        ]

    def __str__(self) -> str:
        return f"#{self.number} {self.title}"

    @property
    def on_board(self) -> bool:
        """Shown to everyone in the company (not hidden, not merged away)."""
        return not self.hidden and self.merged_into_id is None

    @property
    def has_update(self) -> bool:
        """An admin changed something the author hasn't seen yet."""
        return self.staff_updated_at is not None and (
            self.author_seen_at is None or self.staff_updated_at > self.author_seen_at
        )


class SuggestionVote(models.Model):
    """One person's vote for one idea. Deleting the row takes the vote back."""

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="+")
    suggestion = models.ForeignKey(Suggestion, on_delete=models.CASCADE, related_name="votes")
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["suggestion", "member"], name="suggestion_vote_once")
        ]

    def __str__(self) -> str:
        return f"{self.member_id} -> {self.suggestion_id}"


class SuggestionComment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="+")
    suggestion = models.ForeignKey(Suggestion, on_delete=models.CASCADE, related_name="comments")
    # Same private-link rule as Suggestion.author.
    author = models.ForeignKey(
        Member, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    anonymous = models.BooleanField(default=False)
    author_name = models.CharField(max_length=200, blank=True, default="")
    # True for a comment from someone who runs the board (a tenant admin or Soteria
    # Forge), so people can tell an official answer from a coworker's opinion.
    staff = models.BooleanField(default=False)
    # Blank for a status-change note with no words.
    body = models.TextField(max_length=2000, blank=True, default="")
    # A status change this note records, e.g. "planned" (blank for a plain comment).
    status_change = models.CharField(max_length=20, choices=Status, blank=True, default="")
    hidden = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.author_name or 'Anonymous'}: {self.body[:40]}"
