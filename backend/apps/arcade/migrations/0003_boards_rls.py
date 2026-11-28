from django.db import migrations

from apps.tenants.rls import policy_sql

# Every table with a tenant column is under RLS. Boards read across tenants on purpose,
# and only in apps/arcade/boards.py, inside rls.bypass(), selecting public columns only.
TABLES = [
    "arcade_tenantarcade",
    "arcade_arcadebest",
    "arcade_arcadestanding",
    "arcade_leaguestanding",
]


class Migration(migrations.Migration):
    dependencies = [("arcade", "0002_profile_rls")]

    operations = [migrations.RunSQL(*policy_sql(table)) for table in TABLES]
