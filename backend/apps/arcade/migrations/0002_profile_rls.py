from django.db import migrations

from apps.tenants.rls import policy_sql

# Only the member's own arcade profile is tenant-owned. The board tables are platform
# tables by design (apps/arcade/models.py): they hold nothing a board may not show.


class Migration(migrations.Migration):
    dependencies = [("arcade", "0001_initial")]

    operations = [migrations.RunSQL(*policy_sql("arcade_arcadeprofile"))]
