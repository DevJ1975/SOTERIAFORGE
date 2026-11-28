from django.db import migrations

from apps.tenants.rls import policy_sql

TABLES = [
    "programs_program",
    "programs_programcourse",
    "programs_offering",
    "programs_liveclass",
    "programs_registration",
    "programs_seat",
]


class Migration(migrations.Migration):
    dependencies = [("programs", "0001_initial")]
    operations = [migrations.RunSQL(*policy_sql(t)) for t in TABLES]
