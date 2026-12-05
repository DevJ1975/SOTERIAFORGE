from django.db import migrations

from apps.tenants.rls import policy_sql


class Migration(migrations.Migration):
    dependencies = [("accounts", "0006_sign_in_guards")]
    operations = [migrations.RunSQL(*policy_sql("accounts_pinfailure"))]
