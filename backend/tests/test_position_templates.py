"""Position templates from training modules (apps/workforce/templates.py)."""

import copy
import json

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.accounts.models import Role
from apps.learning.models import Course, Enrollment, PublishStatus
from apps.workforce import templates
from apps.workforce.models import (
    PendingRequirement,
    Position,
    PositionKind,
    PositionRequirement,
)
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db

MODULE = "forge-manufacturing"
L01 = "forge-manufacturing/l01-osha"
L07 = "forge-manufacturing/l07-loto"
NFPA = "forge-manufacturing/electrical-qualified-nfpa70e"


def as_(uid):
    return client_for(sign_in(uid))


@pytest.fixture
def org(lakewood):
    make_member(lakewood, "admin", Role.TENANT_ADMIN)
    make_member(lakewood, "instructor", Role.INSTRUCTOR)
    make_member(lakewood, "worker")
    return lakewood


def library_course(tenant, key, status=PublishStatus.PUBLISHED, title=None):
    spec = templates.get_module(MODULE).courses[key]
    return Course.objects.create(
        tenant=tenant, title=title or spec.title, content_key=key, status=status
    )


def apply(positions):
    res = as_("admin").post(
        f"/api/workforce/templates/{MODULE}/apply", {"positions": positions}, format="json"
    )
    return res


# ---------------------------------------------------------------- the data file


def test_the_forge_manufacturing_module_loads():
    module = templates.get_module(MODULE)
    assert module is not None
    names = [p.name for p in module.positions if p.kind == PositionKind.POSITION]
    duties = [p.name for p in module.positions if p.kind == PositionKind.DUTY]
    # Jay approved 13 positions and 10 duty add-ons (2026-12-11).
    assert len(names) == 13
    assert len(duties) == 10
    assert "Industrial Electrician" in names
    assert "LOTO Authorized Employee" in duties


def test_every_requirement_cites_a_reason():
    module = templates.get_module(MODULE)
    for p in module.positions:
        for r in p.requirements:
            assert r.course.cite, f"{p.key} -> {r.course.key} has no citation"


def test_nfpa_70e_is_a_three_year_planned_course_for_electricians():
    module = templates.get_module(MODULE)
    spec = module.courses[NFPA]
    assert spec.status == "planned"
    assert spec.tier == 1
    assert spec.refresher_months == 36
    assert module.position("industrial-electrician").requirement(NFPA)


def test_available_course_keys_match_the_seeded_lessons():
    """Every `available` Forge Manufacturing course is a lesson folder with that courseKey."""
    from django.conf import settings

    root = settings.BASE_DIR / "data" / "forge_manufacturing"
    keys = {
        json.loads(p.read_text(encoding="utf-8"))["courseKey"] for p in root.glob("*/course.json")
    }
    module = templates.get_module(MODULE)
    fm = {k for k, c in module.courses.items() if k.startswith(MODULE) and c.status == "available"}
    assert fm == keys


def module_data():
    path = templates.ROOT / "forge_manufacturing.json"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("break_it", "message"),
    [
        (lambda d: d["positions"][0]["courses"].append("no-such-course"), "unknown course"),
        (lambda d: d["courses"].append(copy.deepcopy(d["courses"][0])), "listed twice"),
        (lambda d: d["courses"][1].update(status="soon"), "status"),
        (lambda d: d["positions"][1].update(name=d["positions"][0]["name"]), "listed twice"),
        (lambda d: d["positions"][0].update(kind="boss"), "kind"),
        (lambda d: d["courses"][1].update(dueWithinDays=-1), "whole number"),
        (lambda d: d["positions"][0].update(include=["nope"]), "unknown group"),
    ],
)
def test_authoring_mistakes_are_reported(break_it, message):
    data = module_data()
    break_it(data)
    with pytest.raises(templates.TemplateError, match=message):
        templates.parse_module(data)


# ---------------------------------------------------------------- matching courses


def test_course_matches_by_key_then_title(org):
    module = templates.get_module(MODULE)
    spec = module.courses[L07]
    assert templates.find_course(org, spec) is None
    # An older seed: the "(prototype)" title, no key.
    old = Course.objects.create(tenant=org, title=spec.titles[0])
    assert templates.find_course(org, spec) == old
    keyed = library_course(org, L07, status=PublishStatus.DRAFT)
    assert templates.find_course(org, spec) == keyed


# ---------------------------------------------------------------- the API


def test_staff_can_list_modules_and_preview(org):
    library_course(org, L01)
    assert as_("worker").get("/api/workforce/templates").status_code == 403
    res = as_("instructor").get("/api/workforce/templates")
    assert res.status_code == 200
    assert res.data[0]["key"] == MODULE
    assert res.data[0]["positions"] == 13
    assert res.data[0]["gaps"] > 0

    res = as_("instructor").get(f"/api/workforce/templates/{MODULE}")
    assert res.status_code == 200
    associate = next(p for p in res.data["positions"] if p["key"] == "production-associate")
    by_key = {r["courseKey"]: r for r in associate["requirements"]}
    assert by_key[L01]["availability"] == "ready"
    assert by_key[L07]["availability"] == "missing"
    assert by_key["site-orientation"]["availability"] == "tenant"
    assert res.data["gaps"][0]["tier"] == 1


def test_only_admins_apply(org):
    res = as_("instructor").post(
        f"/api/workforce/templates/{MODULE}/apply",
        {"positions": [{"key": "production-associate"}]},
        format="json",
    )
    assert res.status_code == 403


def test_apply_creates_positions_requirements_and_pending(org):
    l01 = library_course(org, L01)
    res = apply([{"key": "industrial-electrician"}, {"key": "first-aid-responder"}])
    assert res.status_code == 200, res.data
    assert res.data["result"]["created"] == ["Industrial Electrician", "First Aid / CPR Responder"]

    electrician = Position.objects.get(tenant=org, name="Industrial Electrician")
    assert electrician.template_module == MODULE
    assert electrician.template_key == "industrial-electrician"
    assert electrician.kind == PositionKind.POSITION
    req = PositionRequirement.objects.get(position=electrician, course=l01)
    assert req.onboarding and req.due_within_days == 7
    assert req.cite

    nfpa = PendingRequirement.objects.get(position=electrician, course_key=NFPA)
    assert nfpa.reason == PendingRequirement.Reason.PLANNED
    assert nfpa.refresher_months == 36
    duty = Position.objects.get(tenant=org, name="First Aid / CPR Responder")
    assert duty.kind == PositionKind.DUTY
    assert PendingRequirement.objects.get(position=duty, course_key="first-aid-cpr").reason == (
        PendingRequirement.Reason.EXTERNAL
    )


def test_conditional_courses_start_unticked_and_can_be_chosen(org):
    yard = library_course(org, "forklift/yard-rail")
    apply([{"key": "forklift-operator"}])
    position = Position.objects.get(tenant=org, name="Forklift Operator")
    assert not PositionRequirement.objects.filter(position=position, course=yard).exists()

    res = apply([{"key": "forklift-operator", "courses": ["forklift/yard-rail"]}])
    assert res.data["result"]["updated"] == ["Forklift Operator"]
    assert PositionRequirement.objects.filter(position=position, course=yard).exists()


def test_courses_outside_the_template_are_refused(org):
    res = apply([{"key": "production-associate", "courses": [NFPA]}])
    assert res.status_code == 400


def test_apply_is_additive_and_keeps_the_admins_changes(org):
    l01 = library_course(org, L01)
    apply([{"key": "production-associate"}])
    position = Position.objects.get(tenant=org, name="Production Associate")
    req = PositionRequirement.objects.get(position=position, course=l01)
    req.due_within_days = 21
    req.save()
    position.name = "Line Worker"
    position.save()

    res = apply([{"key": "production-associate"}])
    assert res.data["result"]["updated"] == ["Line Worker"]
    req.refresh_from_db()
    assert req.due_within_days == 21
    assert Position.objects.filter(tenant=org, template_key="production-associate").count() == 1


def test_an_existing_position_with_the_same_name_is_linked(org):
    mine = Position.objects.create(tenant=org, name="machine operator")
    res = apply([{"key": "machine-operator"}])
    assert res.data["result"]["linked"] == ["machine operator"]
    mine.refresh_from_db()
    assert mine.template_key == "machine-operator"


def test_holders_are_enrolled_right_away(org, lakewood):
    l01 = library_course(org, L01)
    position = Position.objects.create(tenant=org, name="Production Associate")
    worker = make_member(lakewood, "w2")
    res = as_("admin").put(
        f"/api/workforce/employees/{worker.pk}",
        {"positions": [{"positionId": str(position.pk), "startsOn": str(timezone.localdate())}]},
        format="json",
    )
    assert res.status_code == 200
    apply([{"key": "production-associate"}])
    assert Enrollment.objects.filter(member=worker, course=l01).exists()


def test_pending_resolves_when_the_course_arrives(org):
    apply([{"key": "production-associate"}])
    position = Position.objects.get(tenant=org, name="Production Associate")
    assert PendingRequirement.objects.filter(position=position, course_key=L07).exists()

    l07 = library_course(org, L07)
    call_command("run_training_matrix", "--no-email")
    assert not PendingRequirement.objects.filter(position=position, course_key=L07).exists()
    req = PositionRequirement.objects.get(position=position, course=l07)
    assert req.cite.startswith("29 CFR 1910.147")


def test_admin_links_their_own_course_to_a_pending_requirement(org):
    apply([{"key": "production-associate"}, {"key": "machine-operator"}])
    pending = PendingRequirement.objects.filter(tenant=org, course_key="site-orientation").first()
    mine = Course.objects.create(tenant=org, title="Lakewood orientation")
    res = as_("admin").post(
        f"/api/workforce/pending/{pending.pk}", {"courseId": str(mine.pk)}, format="json"
    )
    assert res.status_code == 200, res.data
    assert res.data["onboarding"] is True
    assert not PendingRequirement.objects.filter(pk=pending.pk).exists()
    # Linked once for every position waiting on site orientation.
    assert not PendingRequirement.objects.filter(tenant=org, course_key="site-orientation").exists()
    assert PositionRequirement.objects.filter(course=mine).count() == 2

    other = PendingRequirement.objects.filter(tenant=org).first()
    res = as_("admin").delete(f"/api/workforce/pending/{other.pk}")
    assert res.status_code == 204


def test_new_template_courses_show_as_new_after_a_module_update(org, monkeypatch):
    apply([{"key": "production-associate"}])
    position = Position.objects.get(tenant=org, name="Production Associate")
    position.template_version = "2026.11.1"
    position.template_courses = [k for k in position.template_courses if k != L07]
    position.save()

    data = as_("admin").get(f"/api/workforce/templates/{MODULE}").data
    associate = next(p for p in data["positions"] if p["key"] == "production-associate")
    assert associate["outdated"] is True
    new = [r["courseKey"] for r in associate["requirements"] if r["isNew"]]
    assert new == [L07]


def test_unknown_module_is_404(org):
    assert as_("admin").get("/api/workforce/templates/no-such-module").status_code == 404


# ---------------------------------------------------------------- the matrix


def test_matrix_counts_holders_and_shows_draft_required_courses(org, lakewood):
    """The grid said "0 people" under every position: the matrix skipped the count."""
    draft = library_course(org, L01, status=PublishStatus.DRAFT)
    apply([{"key": "production-associate"}])
    position = Position.objects.get(tenant=org, name="Production Associate")
    worker = make_member(lakewood, "w3")
    as_("admin").put(
        f"/api/workforce/employees/{worker.pk}",
        {"positions": [{"positionId": str(position.pk), "startsOn": str(timezone.localdate())}]},
        format="json",
    )
    data = as_("admin").get("/api/workforce/matrix").data
    row = next(p for p in data["positions"] if p["id"] == str(position.pk))
    assert row["holders"] == 1
    assert row["templateKey"] == "production-associate"
    course = next(c for c in data["courses"] if str(c["id"]) == str(draft.pk))
    assert course["status"] == PublishStatus.DRAFT
    assert any(p["courseKey"] == L07 for p in data["pending"])
