"""Error log: every server error and app crash, kept per tenant.

A tenant's admins read their own tenant's entries in the admin app; the Soteria Forge
console reads every tenant's (and the entries with no tenant, such as errors before
sign-in). Rows are protected by row-level security like every other tenant table.
"""

import uuid

from django.db import models


class Source(models.TextChoices):
    SERVER = "server", "Server"
    APP = "app", "App"


class ErrorEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Null: no tenant was known (signed out, platform-level request).
    tenant = models.ForeignKey(
        "tenants.Tenant", null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )
    occurred_at = models.DateTimeField(auto_now_add=True, db_index=True)
    source = models.CharField(max_length=10, choices=Source.choices)
    # api, learner, admin, superadmin, storefront
    app = models.CharField(max_length=20, blank=True)
    status_code = models.PositiveSmallIntegerField(null=True, blank=True)
    method = models.CharField(max_length=10, blank=True)
    # Path only; the query string can carry tokens and is never stored.
    path = models.CharField(max_length=300, blank=True)
    error_type = models.CharField(max_length=120)
    message = models.CharField(max_length=500, blank=True)
    # Traceback or stack trace. Shown only in the Soteria Forge console.
    detail = models.TextField(blank=True)
    member = models.ForeignKey(
        "accounts.Member", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    request_id = models.CharField(max_length=64, blank=True)
    user_agent = models.CharField(max_length=256, blank=True)
    release = models.CharField(max_length=60, blank=True)

    class Meta:
        ordering = ["-occurred_at"]
        indexes = [models.Index(fields=["tenant", "-occurred_at"])]

    def __str__(self) -> str:
        return f"{self.error_type} at {self.path or '?'} ({self.occurred_at:%Y-%m-%d %H:%M})"
