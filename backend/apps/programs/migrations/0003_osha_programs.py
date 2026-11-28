"""Starter OSHA Outreach programs in the academy, as drafts for a superadmin to finish.

They have no cohorts or courses yet: a superadmin copies course content in, schedules
offerings and live classes, then publishes.
"""

from django.db import migrations

PROGRAMS = [
    {
        "slug": "osha-10-construction",
        "title": "OSHA 10-Hour Construction",
        "hours": 10,
        "summary": "Entry-level construction safety: hazard recognition, rights and "
        "responsibilities, and the Focus Four.",
    },
    {
        "slug": "osha-30-construction",
        "title": "OSHA 30-Hour Construction",
        "hours": 30,
        "summary": "In-depth construction safety for supervisors and workers with safety "
        "responsibility.",
    },
    {
        "slug": "osha-10-general-industry",
        "title": "OSHA 10-Hour General Industry",
        "hours": 10,
        "summary": "Workplace safety and health fundamentals for general industry workers.",
    },
    {
        "slug": "osha-30-general-industry",
        "title": "OSHA 30-Hour General Industry",
        "hours": 30,
        "summary": "Comprehensive general industry safety for supervisors and safety leads.",
    },
]


def seed(apps, schema_editor):
    Program = apps.get_model("programs", "Program")
    with schema_editor.connection.cursor() as cur:
        cur.execute("SELECT set_config('app.rls_bypass', 'on', true)")
    for p in PROGRAMS:
        Program.objects.get_or_create(
            tenant_id="academy",
            slug=p["slug"],
            defaults={**p, "kind": "course", "status": "draft"},
        )


def unseed(apps, schema_editor):
    Program = apps.get_model("programs", "Program")
    with schema_editor.connection.cursor() as cur:
        cur.execute("SELECT set_config('app.rls_bypass', 'on', true)")
    Program.objects.filter(
        tenant_id="academy", slug__in=[p["slug"] for p in PROGRAMS], offerings__isnull=True
    ).delete()


class Migration(migrations.Migration):
    dependencies = [("programs", "0002_programs_rls")]
    operations = [migrations.RunPython(seed, unseed)]
