"""The outgoing email queue and the do-not-send list.

Every email Forge sends goes through `apps.mailer.outbox.send`, which stores an
`OutboundEmail` row and tries to deliver it at once. A failed or throttled delivery
stays queued and `manage.py send_queued_email` (a cron, every minute) retries it with
backoff. One row is one recipient, so the hourly count matches how the mail host
counts sends.

Bodies can hold sign-in links and codes, so they are blanked once the email is sent
or given up on; rows are deleted after EMAIL_LOG_RETENTION_DAYS (purge_expired).
"""

import uuid

from django.db import models


class OutboundEmail(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued"
        SENT = "sent"
        FAILED = "failed"  # gave up: permanent error or out of attempts
        SUPPRESSED = "suppressed"  # address is on the do-not-send list
        BOUNCED = "bounced"  # sent, then the receiving server said no

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Null for platform email (superadmin accounts, sign-in codes before a tenant is picked).
    tenant = models.ForeignKey("tenants.Tenant", null=True, blank=True, on_delete=models.CASCADE)
    member = models.ForeignKey(
        "accounts.Member", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    kind = models.CharField(max_length=40)
    urgent = models.BooleanField(default=False)
    to_email = models.EmailField(max_length=254)
    from_email = models.CharField(max_length=300)
    reply_to = models.CharField(max_length=300, blank=True, default="")
    subject = models.CharField(max_length=300)
    text_body = models.TextField(blank=True, default="")
    html_body = models.TextField(blank=True, default="")
    # Rendered when sending, e.g. {"certificate": "<enrollment id>"}.
    attachment = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=12, choices=Status, default=Status.QUEUED)
    attempts = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField()
    last_error = models.CharField(max_length=300, blank=True, default="")
    message_id = models.CharField(max_length=300, blank=True, default="")
    sent_at = models.DateTimeField(null=True, blank=True)
    bounced_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["status", "next_attempt_at"]),
            models.Index(fields=["sent_at"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.kind} to {self.to_email} ({self.status})"


class EmailSuppression(models.Model):
    """An address Forge no longer emails: it hard-bounced, or someone added it by hand.

    Platform-wide: a mailbox that doesn't exist doesn't exist for any tenant. Delete the
    row (Django admin) to start emailing the address again.
    """

    class Reason(models.TextChoices):
        HARD_BOUNCE = "hard_bounce"
        COMPLAINT = "complaint"
        MANUAL = "manual"

    email = models.EmailField(max_length=254, unique=True)
    reason = models.CharField(max_length=20, choices=Reason)
    detail = models.CharField(max_length=300, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"{self.email} ({self.reason})"

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)
