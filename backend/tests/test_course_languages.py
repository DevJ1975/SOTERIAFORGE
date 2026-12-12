"""Translated course copies: language helpers, the translation checker and the matrix."""

import json
from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone

from apps.learning.languages import course_for_language, family_ids, is_rtl, normalize
from apps.learning.models import Course, Enrollment, PublishStatus
from apps.learning.translation_check import compare
from conftest import client_for, make_member, sign_in
from tests.test_workforce import hire, new_position, require  # noqa: F401  (helpers)

# --- helpers -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("es-MX", "es-MX"),
        ("es_mx", "es-MX"),
        ("es", "es-MX"),
        ("pt", "pt-BR"),
        ("pt-PT", "pt-BR"),
        ("ar-SA", "ar"),
        ("EN-us", "en"),
        ("fr", ""),
        ("", ""),
    ],
)
def test_normalize(given, expected):
    assert normalize(given) == expected


def test_only_arabic_is_right_to_left():
    assert is_rtl("ar") and is_rtl("ar-EG")
    assert not is_rtl("es-MX") and not is_rtl("pt-BR") and not is_rtl("en")


# --- translation checker ---------------------------------------------------------

ENGLISH = {
    "title": "Lockout/Tagout",
    "voice": {"id": "nick"},
    "review": {"status": "draft", "reviewer": ""},
    "decks": {
        "a": [
            {
                "id": "a1",
                "layout": "title",
                "blocks": [{"type": "text", "id": "a1-t", "text": "Lock it out."}],
                "narration": {"script": "Every energy source gets a lock.", "voice": "nick"},
            }
        ]
    },
    "quiz": {
        "questions": [
            {
                "id": "q1",
                "prompt": "Who removes a lock?",
                "options": [
                    {"id": "a", "text": "The person who put it on", "isCorrect": True},
                    {"id": "b", "text": "Any supervisor"},
                ],
                "points": 1,
                "cite": "29 CFR 1910.147",
            }
        ]
    },
}


def spanish():
    data = json.loads(json.dumps(ENGLISH))
    data["title"] = "Bloqueo y etiquetado"
    data["voice"] = {"id": "ray-es-mx"}
    data["review"] = {"status": "approved", "reviewer": "Ing. López, CSP"}
    slide = data["decks"]["a"][0]
    slide["blocks"][0]["text"] = "Bloquéalo."
    slide["narration"] = {"script": "Cada fuente de energía lleva un candado.", "voice": "ray"}
    q = data["quiz"]["questions"][0]
    q["prompt"] = "¿Quién quita un candado?"
    q["options"][0]["text"] = "La persona que lo puso"
    q["options"][1]["text"] = "Cualquier supervisor"
    return data


def test_a_faithful_translation_passes():
    report = compare(ENGLISH, spanish())
    assert report.errors == []
    assert report.untranslated == []  # the citation may stay as is


def test_changed_ids_answers_and_shapes_are_errors():
    data = spanish()
    q = data["quiz"]["questions"][0]
    q["options"][0]["isCorrect"] = False
    q["options"][1]["isCorrect"] = True
    q["id"] = "p1"
    data["decks"]["a"][0]["blocks"].append({"type": "text", "id": "x", "text": "extra"})
    del data["quiz"]["questions"][0]["points"]
    errors = compare(ENGLISH, data).errors
    assert any("isCorrect" in e and "must stay" in e for e in errors)
    assert any(".options[1].isCorrect: not in the English file" in e for e in errors)
    assert any(".id: must stay 'q1'" in e for e in errors)
    assert any("blocks: expected a list of 1" in e for e in errors)
    assert any(".points: missing" in e for e in errors)


def test_text_left_in_english_is_listed():
    data = spanish()
    data["quiz"]["questions"][0]["prompt"] = "Who removes a lock?"
    report = compare(ENGLISH, data)
    assert report.ok
    assert report.untranslated == ["$.quiz.questions[0].prompt"]


def test_check_translation_command(tmp_path):
    (tmp_path / "course.json").write_text(json.dumps(ENGLISH), encoding="utf-8")
    local = tmp_path / "i18n" / "es-MX"
    local.mkdir(parents=True)
    (local / "course.json").write_text(json.dumps(spanish()), encoding="utf-8")
    out = StringIO()
    call_command("check_translation", str(tmp_path), "--lang", "es", stdout=out)
    assert "es-MX matches" in out.getvalue()

    bad = spanish()
    bad["quiz"]["questions"][0]["options"].pop()
    (local / "course.json").write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(CommandError):
        call_command("check_translation", str(tmp_path), "--lang", "es-MX", stdout=StringIO())


# --- course families and the training matrix --------------------------------------


@pytest.fixture
def family(lakewood):
    english = Course.objects.create(
        tenant=lakewood, title="Lockout/tagout", status=PublishStatus.PUBLISHED
    )
    spanish_copy = Course.objects.create(
        tenant=lakewood,
        title="Bloqueo y etiquetado",
        status=PublishStatus.PUBLISHED,
        language="es-MX",
        translation_of=english,
    )
    draft_pt = Course.objects.create(
        tenant=lakewood,
        title="Bloqueio e etiquetagem",
        status=PublishStatus.DRAFT,
        language="pt-BR",
        translation_of=english,
    )
    return english, spanish_copy, draft_pt


@pytest.mark.django_db
def test_course_for_language_picks_the_published_copy(family):
    english, spanish_copy, draft_pt = family
    assert course_for_language(english, "es-MX") == spanish_copy
    assert course_for_language(english, "es") == spanish_copy
    assert course_for_language(english, "pt-BR") == english  # draft copies are not used
    assert course_for_language(english, "") == english
    assert course_for_language(spanish_copy, "en") == english
    assert set(family_ids(spanish_copy)) == {english.pk, spanish_copy.pk, draft_pt.pk}


@pytest.mark.django_db
def test_matrix_enrolls_each_worker_in_their_language(lakewood, family):
    english, spanish_copy, _ = family
    make_member(lakewood, "admin", "tenant_admin")
    maria = make_member(lakewood, "maria")
    maria.language = "es-MX"
    maria.save()
    joe = make_member(lakewood, "joe")
    pos = new_position()
    require(pos, english, dueWithinDays=30)
    hire(maria, pos)
    hire(joe, pos)
    assert Enrollment.objects.get(member=maria).course == spanish_copy
    assert Enrollment.objects.get(member=joe).course == english


@pytest.mark.django_db
def test_an_enrollment_in_any_copy_meets_the_requirement(lakewood, family):
    english, spanish_copy, _ = family
    make_member(lakewood, "admin", "tenant_admin")
    worker = make_member(lakewood, "worker")  # English preference
    done = Enrollment.objects.create(
        tenant=lakewood, course=spanish_copy, member=worker, completed_at=timezone.now()
    )
    pos = new_position()
    require(pos, english)
    hire(worker, pos)
    assert list(Enrollment.objects.filter(member=worker)) == [done]
    res = client_for(sign_in("admin")).get(f"/api/workforce/employees/{worker.pk}")
    assert res.status_code == 200
