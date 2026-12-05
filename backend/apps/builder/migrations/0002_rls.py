from django.db import migrations

from apps.tenants.rls import policy_sql


class Migration(migrations.Migration):
    dependencies = [("builder", "0001_initial")]
    operations = [
        migrations.RunSQL(*policy_sql("builder_deck")),
        migrations.RunSQL(*policy_sql("builder_deckversion")),
    ]
