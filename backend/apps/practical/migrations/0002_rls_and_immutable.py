from django.db import migrations

from apps.tenants.rls import policy_sql

TABLE = "practical_practicalevaluation"

# A practical evaluation is a compliance record: corrections are new rows that name the
# row they supersede, so nothing may change or remove a stored one.
FORBID = f"""
CREATE FUNCTION {TABLE}_immutable() RETURNS trigger AS $$
BEGIN
  RAISE EXCEPTION '{TABLE} is immutable (% blocked)', TG_OP;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER {TABLE}_immutable
  BEFORE UPDATE OR DELETE ON {TABLE}
  FOR EACH ROW EXECUTE FUNCTION {TABLE}_immutable();
"""

ALLOW = f"""
DROP TRIGGER IF EXISTS {TABLE}_immutable ON {TABLE};
DROP FUNCTION IF EXISTS {TABLE}_immutable();
"""


class Migration(migrations.Migration):
    dependencies = [("practical", "0001_initial")]
    operations = [
        migrations.RunSQL(*policy_sql(TABLE)),
        migrations.RunSQL(FORBID, ALLOW),
    ]
