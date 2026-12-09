from django.db import migrations

from apps.tenants.rls import policy_sql


class Migration(migrations.Migration):
    """The queue holds tenant rows; the do-not-send list is platform-wide (no tenant)."""

    dependencies = [("mailer", "0001_initial")]
    operations = [migrations.RunSQL(*policy_sql("mailer_outboundemail"))]
