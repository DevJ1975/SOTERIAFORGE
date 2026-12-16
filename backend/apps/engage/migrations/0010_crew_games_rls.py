from django.db import migrations

from apps.tenants.rls import policy_sql


class Migration(migrations.Migration):
    dependencies = [("engage", "0009_crew_games")]
    operations = [
        migrations.RunSQL(*policy_sql(table))
        for table in ["engage_gameset", "engage_crewgame", "engage_crewgamemove"]
    ]
