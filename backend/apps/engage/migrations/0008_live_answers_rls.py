from django.db import migrations

from apps.tenants.rls import policy_sql


class Migration(migrations.Migration):
    dependencies = [("engage", "0007_live_answers_and_hazard_board")]
    operations = [
        migrations.RunSQL(*policy_sql(table))
        for table in [
            "engage_beatanswer",
            "engage_hazardboard",
            "engage_boardgame",
            "engage_boardanswer",
        ]
    ]
