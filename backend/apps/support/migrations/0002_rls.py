from django.db import migrations

from apps.tenants.rls import policy_sql


class Migration(migrations.Migration):
    dependencies = [("support", "0001_initial")]

    operations = [
        migrations.RunSQL(*policy_sql("support_ticket")),
        migrations.RunSQL(*policy_sql("support_ticketmessage")),
        migrations.RunSQL(*policy_sql("support_ticketcounter")),
    ]
