"""Every Forge build names its game and version in each statement; the session keeps
the first one it sees, so admins and the arcade know which version a learner played."""

# ruff: noqa: F811 (the imported `lesson` fixture is requested by name)

import pytest

from apps.standards.cmi5 import COMPLETED, INITIALIZED, app_version_extension
from apps.standards.models import AuSession, AuStatement
from tests.test_cmi5 import as_, au, fetch, launch, lesson, send, statement  # noqa: F401

pytestmark = pytest.mark.django_db

EXT = "https://soteriaforge.com/xapi/extensions/app-version"


def with_version(body, value):
    body["context"]["extensions"][EXT] = value
    return body


def test_the_extension_key_is_the_documented_one():
    assert app_version_extension() == EXT


def test_the_session_records_the_build_the_learner_played(lesson):
    launched = launch(lesson).data
    client = au(fetch(launched).data["auth-token"])
    first = with_version(
        statement(launched, INITIALIZED),
        {"app": "fire-trainer", "version": "1.4.0", "build": "212"},
    )
    assert send(client, first).status_code == 200
    session = AuSession.objects.get(pk=launched["id"])
    assert (session.app_id, session.app_version, session.app_build) == (
        "fire-trainer",
        "1.4.0",
        "212",
    )
    # A later statement cannot change it: a build does not change mid-run.
    later = with_version(statement(launched, COMPLETED), {"app": "x", "version": "9.9.9"})
    assert send(client, later).status_code == 200
    session.refresh_from_db()
    assert session.app_version == "1.4.0"
    # The stored statement keeps the extension, so it reaches the tenant's own LRS too.
    stored = AuStatement.objects.filter(session=session).first().payload
    assert stored["context"]["extensions"][EXT]["version"] == "1.4.0"
    status = as_("learner").get(f"/api/standards/cmi5/sessions/{launched['id']}").data
    assert status["app"] == {"id": "fire-trainer", "version": "1.4.0", "build": "212"}


def test_a_plain_string_counts_as_the_version_and_junk_is_ignored(lesson):
    launched = launch(lesson).data
    client = au(fetch(launched).data["auth-token"])
    junk = with_version(statement(launched, INITIALIZED), {"app": "fire-trainer"})
    assert send(client, junk).status_code == 200
    session = AuSession.objects.get(pk=launched["id"])
    assert session.app_version == ""
    plain = with_version(statement(launched, COMPLETED), "1.5.5" + "x" * 60)
    assert send(client, plain).status_code == 200
    session.refresh_from_db()
    assert session.app_version == ("1.5.5" + "x" * 60)[:40]
    assert session.app_id == ""


def test_an_older_build_without_the_extension_still_works(lesson):
    launched = launch(lesson).data
    client = au(fetch(launched).data["auth-token"])
    assert send(client, statement(launched, INITIALIZED)).status_code == 200
    status = as_("learner").get(f"/api/standards/cmi5/sessions/{launched['id']}").data
    assert status["app"] is None
