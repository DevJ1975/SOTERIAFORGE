# Row-level security: each company's ideas, votes, comments and counter are visible
# only inside that company's requests (or with the platform bypass).
from django.db import migrations

from apps.tenants.rls import policy_sql


class Migration(migrations.Migration):
    dependencies = [("suggestions", "0001_initial")]

    operations = [
        migrations.RunSQL(*policy_sql("suggestions_suggestion")),
        migrations.RunSQL(*policy_sql("suggestions_suggestionvote")),
        migrations.RunSQL(*policy_sql("suggestions_suggestioncomment")),
        migrations.RunSQL(*policy_sql("suggestions_suggestioncounter")),
    ]
