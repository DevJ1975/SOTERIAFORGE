import secrets

from django.db import migrations, models

import apps.tenants.models

LIBRARY_TENANT_ID = "library"


def assign_numbers(apps, schema_editor):
    Tenant = apps.get_model("tenants", "Tenant")
    used = set(
        Tenant.objects.exclude(identity_number=None).values_list("identity_number", flat=True)
    )
    for tenant in Tenant.objects.filter(identity_number=None).exclude(pk=LIBRARY_TENANT_ID):
        number = str(100_000 + secrets.randbelow(900_000))
        while number in used:
            number = str(100_000 + secrets.randbelow(900_000))
        used.add(number)
        tenant.identity_number = number
        tenant.save(update_fields=["identity_number"])


class Migration(migrations.Migration):
    dependencies = [("tenants", "0004_tenant_modules_public_tenant")]

    operations = [
        migrations.AddField(
            model_name="tenant",
            name="identity_number",
            field=models.CharField(blank=True, editable=False, max_length=6, null=True),
        ),
        migrations.RunPython(assign_numbers, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="tenant",
            name="identity_number",
            field=models.CharField(
                blank=True,
                editable=False,
                max_length=6,
                null=True,
                unique=True,
                validators=[apps.tenants.models.identity_number_format],
            ),
        ),
    ]
