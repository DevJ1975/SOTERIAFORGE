from django.db import migrations

from apps.tenants.rls import policy_sql

TABLES = (
    "identity_identityprovider",
    "identity_externalidentity",
    "identity_directorysettings",
    "identity_directoryprofile",
    "identity_scimtoken",
    "identity_ssoattempt",
)


class Migration(migrations.Migration):
    dependencies = [("identity", "0001_initial")]
    operations = [migrations.RunSQL(*policy_sql(table)) for table in TABLES]
