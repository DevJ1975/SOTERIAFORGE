from django.db import migrations

from apps.tenants.rls import policy_sql


class Migration(migrations.Migration):
    dependencies = [("builder", "0007_slide_answer")]
    operations = [migrations.RunSQL(*policy_sql("builder_slideanswer"))]
