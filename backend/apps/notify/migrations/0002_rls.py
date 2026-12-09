from django.db import migrations

from apps.tenants.rls import policy_sql


class Migration(migrations.Migration):
    dependencies = [("notify", "0001_initial")]
    operations = [
        migrations.RunSQL(*policy_sql(table)) for table in ["notify_pushdevice", "notify_pushmessage"]
    ]
