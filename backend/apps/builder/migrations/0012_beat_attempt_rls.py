from django.db import migrations

from apps.tenants.rls import policy_sql


class Migration(migrations.Migration):
    dependencies = [("builder", "0011_beatattempt")]
    operations = [migrations.RunSQL(*policy_sql("builder_beatattempt"))]
