# The "signoff" lesson type (supervisor floor check). Choices only: no table change.
# If another 0015 lands on main first, renumber this one and point it at that one.

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("learning", "0015_course_versions"),
    ]

    operations = [
        migrations.AlterField(
            model_name="lesson",
            name="content_type",
            field=models.CharField(
                choices=[
                    ("video", "video"),
                    ("scorm", "scorm"),
                    ("cmi5", "cmi5"),
                    ("quiz", "quiz"),
                    ("game", "game"),
                    ("unity", "unity"),
                    ("slides", "slides"),
                    ("signoff", "signoff"),
                ],
                max_length=20,
            ),
        ),
    ]
