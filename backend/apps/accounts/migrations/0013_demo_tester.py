from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0012_email_sign_in_code")]

    operations = [
        migrations.AddField(
            model_name="member",
            name="demo_tester",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="member",
            name="access_expires_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
