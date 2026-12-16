"""Demo reset: let a sales demo tenant's write-once history be wiped, and nothing else's.

The XP ledger and practical evaluations are write-once (triggers in gamification 0002
and practical 0002). For a demo tenant (plan "demo", fiction only) the superadmin's
"Reset demo" button has to clear them so the demo story starts over. The carve-out is
held in the database, not the app:

- The triggers let a DELETE through only when the row's tenant has plan "demo" AND the
  transaction set `forge.demo_purge` to that tenant's id. UPDATE stays blocked always.
- `forge_demo_purge(tenant)` (SECURITY DEFINER, owned by the migration owner) is the only
  way the runtime role can delete XP rows (it has no DELETE privilege on that table). It
  refuses any tenant whose plan isn't "demo".

A customer tenant's records stay as immutable as before. The API also refuses to turn
an existing tenant into a demo one (apps/tenants/admin_views.py).

Also adds `DemoBaseline`: the sign-in sheet's password hashes (so a reset can put back a
password someone changed during a demo) and when the demo was last reset.
"""

import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models

from apps.tenants.rls import policy_sql

XP = "gamification_xpevent"
PRACTICAL = "practical_practicalevaluation"

DEMO_DELETE_OK = """
  IF TG_OP = 'DELETE'
     AND current_setting('forge.demo_purge', true) = OLD.tenant_id
     AND EXISTS (SELECT 1 FROM tenants_tenant t WHERE t.id = OLD.tenant_id AND t.plan = 'demo')
  THEN
    RETURN OLD;
  END IF;
"""

FORWARD = f"""
CREATE OR REPLACE FUNCTION {XP}_append_only() RETURNS trigger AS $$
BEGIN
{DEMO_DELETE_OK}
  RAISE EXCEPTION '{XP} is append-only (% blocked)', TG_OP;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION {PRACTICAL}_immutable() RETURNS trigger AS $$
BEGIN
{DEMO_DELETE_OK}
  RAISE EXCEPTION '{PRACTICAL} is immutable (% blocked)', TG_OP;
END;
$$ LANGUAGE plpgsql;

CREATE FUNCTION forge_demo_purge(p_tenant text) RETURNS integer[]
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE
  xp_count integer;
  practical_count integer;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM tenants_tenant WHERE id = p_tenant AND plan = 'demo') THEN
    RAISE EXCEPTION 'forge_demo_purge: % is not a demo tenant', p_tenant;
  END IF;
  PERFORM set_config('forge.demo_purge', p_tenant, true);
  DELETE FROM {PRACTICAL} WHERE tenant_id = p_tenant;
  GET DIAGNOSTICS practical_count = ROW_COUNT;
  DELETE FROM {XP} WHERE tenant_id = p_tenant;
  GET DIAGNOSTICS xp_count = ROW_COUNT;
  PERFORM set_config('forge.demo_purge', '', true);
  RETURN ARRAY[xp_count, practical_count];
END;
$$;

REVOKE ALL ON FUNCTION forge_demo_purge(text) FROM PUBLIC;
"""

REVERSE = f"""
DROP FUNCTION IF EXISTS forge_demo_purge(text);

CREATE OR REPLACE FUNCTION {XP}_append_only() RETURNS trigger AS $$
BEGIN
  RAISE EXCEPTION '{XP} is append-only (% blocked)', TG_OP;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION {PRACTICAL}_immutable() RETURNS trigger AS $$
BEGIN
  RAISE EXCEPTION '{PRACTICAL} is immutable (% blocked)', TG_OP;
END;
$$ LANGUAGE plpgsql;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("tenants", "0007_tenant_site_profile"),
        ("accounts", "0013_demo_tester"),
        ("gamification", "0006_alter_xpevent_source"),
        ("practical", "0002_rls_and_immutable"),
    ]

    operations = [
        migrations.CreateModel(
            name="DemoBaseline",
            fields=[
                (
                    "tenant",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        primary_key=True,
                        related_name="demo_baseline",
                        serialize=False,
                        to="tenants.tenant",
                    ),
                ),
                ("credentials", models.JSONField(blank=True, default=dict)),
                ("taken_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("last_reset_at", models.DateTimeField(blank=True, null=True)),
                (
                    "last_reset_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="accounts.member",
                    ),
                ),
            ],
        ),
        migrations.RunSQL(*policy_sql("tenants_demobaseline")),
        migrations.RunSQL(FORWARD, REVERSE),
    ]
