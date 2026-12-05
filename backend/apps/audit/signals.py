"""Audit entries for changes made outside the API's own views."""

from django.contrib.admin.models import LogEntry
from django.db.models.signals import post_save
from django.dispatch import receiver
from oauth2_provider.models import get_application_model

from apps.tenants import rls

from .models import record

_ADMIN_ACTIONS = {1: "added", 2: "changed", 3: "deleted"}


@receiver(post_save, sender=LogEntry, dispatch_uid="audit.django_admin")
def django_admin_change(sender, instance: LogEntry, created: bool, **kwargs) -> None:
    """Mirror Django admin edits (normally break-glass only) into the audit trail."""
    if not created:
        return
    with rls.bypass():
        _record_admin(instance)


def _record_admin(instance: LogEntry) -> None:
    record(
        action=f"django_admin.{_ADMIN_ACTIONS.get(instance.action_flag, 'changed')}",
        object=f"{instance.content_type.app_label}.{instance.content_type.model}"
        if instance.content_type_id
        else "",
        object_id=instance.object_id or "",
        object_repr=instance.object_repr,
        staff_user=instance.user.get_username(),
    )


@receiver(post_save, sender=get_application_model(), dispatch_uid="audit.oauth_client")
def oauth_client_registered(sender, instance, created: bool, **kwargs) -> None:
    """An AI assistant (or other OAuth client) registered to call the MCP endpoint."""
    if not created:
        return
    with rls.bypass():
        record(
            action="oauth.client.registered",
            target=instance,
            name=instance.name,
            redirect_uris=instance.redirect_uris.split(),
        )
