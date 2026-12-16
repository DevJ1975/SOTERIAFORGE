from django.db import migrations

from apps.tenants.rls import policy_sql


class Migration(migrations.Migration):
    dependencies = [("errorlog", "0001_initial")]

    operations = [migrations.RunSQL(*policy_sql("errorlog_errorevent"))]
