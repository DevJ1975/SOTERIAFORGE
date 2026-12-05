from django.db import migrations

from apps.tenants.rls import policy_sql


class Migration(migrations.Migration):
    dependencies = [("programs", "0004_seat_invite")]
    operations = [migrations.RunSQL(*policy_sql("programs_seatinvite"))]
