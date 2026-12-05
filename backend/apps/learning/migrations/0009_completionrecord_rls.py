from django.db import migrations

from apps.tenants.rls import policy_sql


class Migration(migrations.Migration):
    dependencies = [("learning", "0008_enrollment_cycle_completionrecord")]
    operations = [migrations.RunSQL(*policy_sql("learning_completionrecord"))]
