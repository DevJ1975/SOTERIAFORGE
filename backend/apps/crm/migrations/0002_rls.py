from django.db import migrations

from apps.tenants.rls import policy_sql

TABLES = ["crm_lead", "crm_crmevent", "crm_crmlink"]


class Migration(migrations.Migration):
    dependencies = [("crm", "0001_initial")]
    operations = [migrations.RunSQL(*policy_sql(table)) for table in TABLES]
