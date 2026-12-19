# Android devices (Firebase Cloud Messaging) next to Apple ones. Existing rows are all
# iPhones and iPads, hence the default. FCM tokens are longer than APNs ones.
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("notify", "0004_announcement_rls")]

    operations = [
        migrations.AddField(
            model_name="pushdevice",
            name="platform",
            field=models.CharField(
                choices=[("ios", "Ios"), ("android", "Android")], default="ios", max_length=10
            ),
        ),
        migrations.AlterField(
            model_name="pushdevice",
            name="token",
            field=models.CharField(max_length=500, unique=True),
        ),
    ]
