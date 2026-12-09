from django.db import migrations

from apps.tenants.rls import policy_sql

TABLES = [
    "workforce_position",
    "workforce_positionrequirement",
    "workforce_employeeprofile",
    "workforce_positionassignment",
    "workforce_trainingassignment",
    "workforce_matrixsettings",
    "workforce_trainingnotice",
]


class Migration(migrations.Migration):
    dependencies = [("workforce", "0001_initial")]
    operations = [migrations.RunSQL(*policy_sql(t)) for t in TABLES]
