"""Switch the training matrix on for existing tenants (new tenants get every module)."""

from django.db import migrations

KEY = "training_matrix"


def enable(apps, schema_editor):
    schema_editor.execute("SELECT set_config('app.rls_bypass', 'on', true)")
    Tenant = apps.get_model("tenants", "Tenant")
    for tenant in Tenant.objects.all():
        modules = list(tenant.modules or [])
        if KEY not in modules:
            tenant.modules = [*modules, KEY]
            tenant.save(update_fields=["modules"])


def disable(apps, schema_editor):
    schema_editor.execute("SELECT set_config('app.rls_bypass', 'on', true)")
    Tenant = apps.get_model("tenants", "Tenant")
    for tenant in Tenant.objects.all():
        if KEY in (tenant.modules or []):
            tenant.modules = [m for m in tenant.modules if m != KEY]
            tenant.save(update_fields=["modules"])


class Migration(migrations.Migration):
    dependencies = [("workforce", "0002_workforce_rls"), ("tenants", "0004_tenant_modules_public_tenant")]
    operations = [migrations.RunPython(enable, disable)]
