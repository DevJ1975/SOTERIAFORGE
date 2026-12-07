"""Switch the new course builder module on for existing tenants.

New tenants get it from `default_modules()`; a superadmin can switch it off per tenant.
"""

from django.db import migrations

KEY = "course_builder"


def forwards(apps, schema_editor):
    Tenant = apps.get_model("tenants", "Tenant")
    for tenant in Tenant.objects.all():
        modules = list(tenant.modules or [])
        if KEY not in modules:
            tenant.modules = [*modules, KEY]
            tenant.save(update_fields=["modules"])


def backwards(apps, schema_editor):
    Tenant = apps.get_model("tenants", "Tenant")
    for tenant in Tenant.objects.all():
        if KEY in (tenant.modules or []):
            tenant.modules = [k for k in tenant.modules if k != KEY]
            tenant.save(update_fields=["modules"])


class Migration(migrations.Migration):
    dependencies = [("tenants", "0005_tenant_identity_number")]
    operations = [migrations.RunPython(forwards, backwards)]
