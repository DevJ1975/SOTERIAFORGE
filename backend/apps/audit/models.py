import json
import logging

from django.db import models, transaction

from .context import current

audit_log = logging.getLogger("forge.audit")


class AuditEntry(models.Model):
    """Append-only record of every grade, XP, badge, credential and role action.

    Written in the same transaction as the change it records (see `record`).
    Rows are never updated or deleted by the application.
    """

    tenant = models.ForeignKey(
        "tenants.Tenant", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    actor = models.ForeignKey(
        "accounts.Member", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    action = models.CharField(max_length=100)  # e.g. "member.role.set"
    target_type = models.CharField(max_length=50, blank=True, default="")
    target_id = models.CharField(max_length=128, blank=True, default="")
    details = models.JSONField(default=dict, blank=True)
    # Where the action came from (apps/audit/context.py); empty outside a request.
    ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=256, blank=True, default="")
    request_id = models.CharField(max_length=64, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["tenant", "-created_at"])]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action} {self.target_type}:{self.target_id}"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise RuntimeError("Audit entries are append-only")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("Audit entries are append-only")


def record(*, action: str, actor=None, tenant=None, target=None, **details) -> AuditEntry:
    """Append an audit entry. Call inside the transaction that makes the change.

    Once that transaction commits, the entry is also written as one JSON line to the
    `forge.audit` logger: an off-database copy that a log drain keeps for the
    retention period, so a database restore or a superuser can't silently lose it.
    """
    context = current()
    entry = AuditEntry.objects.create(
        action=action,
        actor=actor,
        tenant=tenant,
        target_type=type(target).__name__ if target is not None else "",
        target_id=str(target.pk) if target is not None else "",
        details=details,
        ip=context.ip,
        user_agent=context.user_agent,
        request_id=context.request_id,
    )
    transaction.on_commit(lambda: audit_log.info(log_line(entry)))
    return entry


def as_dict(entry: AuditEntry) -> dict:
    return {
        "id": entry.pk,
        "at": entry.created_at.isoformat(),
        "action": entry.action,
        "tenant": entry.tenant_id,
        "actor": str(entry.actor_id) if entry.actor_id else None,
        "targetType": entry.target_type,
        "targetId": entry.target_id,
        "details": entry.details,
        "ip": entry.ip,
        "userAgent": entry.user_agent,
        "requestId": entry.request_id,
    }


def log_line(entry: AuditEntry) -> str:
    return json.dumps({"audit": as_dict(entry)}, default=str, sort_keys=True)
