from django.db import migrations

from apps.tenants.rls import policy_sql

TABLES = ["crm_ghlproduct", "crm_ghlpayment"]


class Migration(migrations.Migration):
    dependencies = [("crm", "0003_payments")]
    operations = [migrations.RunSQL(*policy_sql(table)) for table in TABLES]
