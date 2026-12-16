"""picture_path: where the course loaders find a picture, including borrowed ones.

A course can list a picture with `"from": "general-industry/pit"` to reuse that library
lesson's file instead of keeping its own copy (Warehouse Safety: Dock to Rack does this
for about twenty pictures). These checks need no database and no Rust wheels.
"""

from pathlib import Path

import pytest
from django.conf import settings
from django.core.management.base import CommandError

from apps.standards.management.commands.seed_forklift_demo import LIBRARY, picture_path


def test_a_picture_without_from_comes_from_the_course_media_folder(tmp_path):
    assert picture_path(tmp_path, {"file": "cover.jpg"}) == tmp_path / "media" / "cover.jpg"


def test_a_borrowed_picture_comes_from_the_named_library_lesson(tmp_path):
    path = picture_path(tmp_path, {"file": "eye_contact.jpg", "from": "general-industry/pit"})
    assert path == (LIBRARY / "general-industry" / "pit" / "media" / "eye_contact.jpg").resolve()
    assert path.is_file()


def test_the_library_is_the_repo_data_folder():
    assert Path(settings.BASE_DIR) / "data" / "library" == LIBRARY


@pytest.mark.parametrize("borrowed", ["../../..", "general-industry/../../../etc", "/etc"])
def test_a_borrowed_picture_cannot_point_outside_the_library(tmp_path, borrowed):
    # course.json is content, not code: a typo or a bad edit must not let the loader
    # read (and upload) a file from elsewhere on the server.
    with pytest.raises(CommandError):
        picture_path(tmp_path, {"file": "passwd", "from": borrowed})
