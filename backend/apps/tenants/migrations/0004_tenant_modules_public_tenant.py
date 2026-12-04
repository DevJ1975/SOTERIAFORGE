from django.db import migrations, models

from apps.tenants import rls
from apps.tenants.modules import default_modules

PUBLIC_ID = "academy"


def create_public(apps, schema_editor):
    from apps.gamification.badges import DEFAULT_BADGES

    Tenant = apps.get_model("tenants", "Tenant")
    Badge = apps.get_model("gamification", "Badge")
    tenant, _ = Tenant.objects.get_or_create(
        id=PUBLIC_ID,
        defaults={
            "name": "Soteria Forge Academy",
            "status": "active",
            "plan": "platform",
            "branding": {"colors": {}},
            "modules": default_modules(),
        },
    )
    # The starter badges a provisioned tenant gets (`ensure_default_badges`). Seeded
    # here, after the gamification catalog migration, so every database ends up with
    # exactly one set whichever order the two apps' migrations ran in.
    rls.set_bypass(True)
    try:
        for order, (key, name, icon, kind, rule, target, text) in enumerate(DEFAULT_BADGES):
            Badge.objects.get_or_create(
                tenant=tenant,
                key=key,
                defaults={
                    "name": name,
                    "icon": icon,
                    "kind": kind,
                    "rule": rule,
                    "target": target,
                    "description": text,
                    "order": order,
                },
            )
    finally:
        rls.set_bypass(False)


def remove_public(apps, schema_editor):
    Tenant = apps.get_model("tenants", "Tenant")
    Badge = apps.get_model("gamification", "Badge")
    if Tenant.objects.filter(id=PUBLIC_ID, members__isnull=True).exists():
        rls.set_bypass(True)
        try:
            Badge.objects.filter(tenant_id=PUBLIC_ID).delete()
        finally:
            rls.set_bypass(False)
        Tenant.objects.filter(id=PUBLIC_ID).delete()
        # Fire the deferred FK checks now: the next step alters tenants_tenant, which
        # Postgres refuses while trigger events are pending.
        schema_editor.execute("SET CONSTRAINTS ALL IMMEDIATE")


class Migration(migrations.Migration):
    dependencies = [
        ("tenants", "0003_drop_firebase"),
        # Seed the academy's badges after the starter-catalog migration has run.
        ("gamification", "0004_badges_rls"),
    ]
    operations = [
        migrations.AddField(
            model_name="tenant",
            name="modules",
            field=models.JSONField(blank=True, default=default_modules),
        ),
        migrations.RunPython(create_public, remove_public),
    ]
