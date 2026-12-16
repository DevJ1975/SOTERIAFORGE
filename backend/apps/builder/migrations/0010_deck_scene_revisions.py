from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("builder", "0009_answer_cycle")]

    operations = [
        migrations.AddField(
            model_name="deck",
            name="scene_revisions",
            field=models.JSONField(blank=True, default=dict),
        ),
    ]
