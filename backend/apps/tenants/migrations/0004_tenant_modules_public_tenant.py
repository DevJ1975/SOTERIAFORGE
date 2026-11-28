from django.db import migrations, models

from apps.tenants.modules import default_modules

PUBLIC_ID = "academy"


def create_public(apps, schema_editor):
    Tenant = apps.get_model("tenants", "Tenant")
    Tenant.objects.get_or_create(
        id=PUBLIC_ID,
        defaults={
            "name": "Soteria Forge Academy",
            "status": "active",
            "plan": "platform",
            "branding": {"colors": {}},
            "modules": default_modules(),
        },
    )


def remove_public(apps, schema_editor):
    Tenant = apps.get_model("tenants", "Tenant")
    Tenant.objects.filter(id=PUBLIC_ID, members__isnull=True).delete()


class Migration(migrations.Migration):
    dependencies = [("tenants", "0003_drop_firebase")]
    operations = [
        migrations.AddField(
            model_name="tenant",
            name="modules",
            field=models.JSONField(blank=True, default=default_modules),
        ),
        migrations.RunPython(create_public, remove_public),
    ]
