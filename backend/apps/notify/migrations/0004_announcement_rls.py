# Row-level security: a company's announcements (its own and the ones Forge sent it)
# are visible only inside that company's requests, or with the platform bypass.
from django.db import migrations

from apps.tenants.rls import policy_sql


class Migration(migrations.Migration):
    dependencies = [("notify", "0003_announcements")]
    operations = [migrations.RunSQL(*policy_sql("notify_announcement"))]
