"""Practical (workplace) evaluation records: who may record and read them, what the
server computes, and that a stored record never changes."""

import datetime

import pytest
from django.db import connection, transaction
from django.db.migrations.loader import MigrationLoader

from apps.accounts.models import Member, Role
from apps.audit.models import AuditEntry
from apps.learning.models import Course
from apps.practical.models import PracticalEvaluation, add_years, next_evaluation_due
from apps.practical.skills import SKILL_IDS
from apps.tenants import rls
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db

URL = "/api/practical/evaluations"
TABLE = "practical_practicalevaluation"


@pytest.fixture
def people(lakewood, acme):
    return {
        "admin": make_member(lakewood, "admin", Role.TENANT_ADMIN, display_name="Ada Admin"),
        "trainer": make_member(lakewood, "trainer", Role.INSTRUCTOR, display_name="Tom Trainer"),
        "olivia": make_member(lakewood, "olivia", display_name="Olivia Operator"),
        "liam": make_member(lakewood, "liam", display_name="Liam Learner"),
        "gone": make_member(lakewood, "gone", status=Member.Status.DEACTIVATED),
        "wile": make_member(acme, "wile", Role.INSTRUCTOR),
        "roadrunner": make_member(acme, "roadrunner"),
        "root": Member.objects.create(email="root@example.com", role=Role.SUPERADMIN),
    }


def as_(uid, tenant=None):
    return client_for(sign_in(uid), tenant)


def skills(**overrides):
    return [{"id": i, "result": overrides.get(f"s{i}", "pass"), "note": ""} for i in SKILL_IDS]


def body(operator, **extra):
    return {
        "operatorId": str(operator.pk),
        "truckType": "counterbalance_sit_down",
        "truckModel": "Toyota 8FGCU25",
        "site": "Dock 4",
        "trainingDate": "2026-11-20",
        "evaluationDate": "2026-11-27",
        "skills": skills(),
        "notes": "Smooth on the ramp.",
        **extra,
    }


def create(uid="trainer", **kw):
    return as_(uid).post(URL, kw.pop("payload", None) or body(**kw), format="json")


# --- migrations and RLS ---------------------------------------------------------------


def test_rls_migration_is_the_leaf_and_the_table_has_forced_rls():
    graph = MigrationLoader(connection, ignore_no_migrations=True).graph
    assert ("practical", "0002_rls_and_immutable") in graph.leaf_nodes("practical")
    with connection.cursor() as cur:
        cur.execute(
            "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = %s", [TABLE]
        )
        assert cur.fetchone() == (True, True)
        cur.execute(
            "SELECT count(*) FROM pg_policies WHERE tablename = %s AND policyname = %s",
            [TABLE, "tenant_isolation"],
        )
        assert cur.fetchone() == (1,)


def test_rls_hides_and_blocks_other_tenants_rows(people, lakewood, acme):
    assert create(operator=people["olivia"]).status_code == 201
    rls.set_bypass(False)
    rls.set_tenant("acme")
    assert PracticalEvaluation.objects.count() == 0
    with pytest.raises(Exception, match="row-level security"), transaction.atomic():
        PracticalEvaluation.objects.create(
            tenant=lakewood,
            operator=people["olivia"],
            evaluator=people["trainer"],
            truck_type="other",
            training_date=datetime.date(2026, 1, 1),
            evaluation_date=datetime.date(2026, 1, 2),
            skills={},
        )
    rls.set_tenant("lakewood")
    assert PracticalEvaluation.objects.count() == 1


# --- create: permissions -----------------------------------------------------------------


def test_instructor_records_an_evaluation_as_the_evaluator_and_it_is_audited(people):
    response = create(operator=people["olivia"])
    assert response.status_code == 201, response.data
    data = response.data
    assert data["operator"]["displayName"] == "Olivia Operator"
    assert data["evaluator"]["id"] == str(people["trainer"].pk)
    assert data["truckTypeLabel"] == "Counterbalance sit-down"
    assert [s["id"] for s in data["skills"]] == list(SKILL_IDS)
    assert data["skills"][0]["name"] == "Pre-shift inspection"
    assert data["result"] == "pass"
    assert data["nextEvaluationDue"] == "2029-11-27"
    entry = AuditEntry.objects.get(action="practical.evaluation.recorded")
    assert entry.actor == people["trainer"]
    assert entry.target_id == data["id"]
    assert entry.details["result"] == "pass"


def test_tenant_admin_can_record_too(people):
    assert create("admin", operator=people["olivia"]).status_code == 201


def test_evaluator_in_the_body_is_ignored(people):
    response = create(operator=people["olivia"], evaluatorId=str(people["admin"].pk))
    assert response.data["evaluator"]["id"] == str(people["trainer"].pk)


@pytest.mark.parametrize("uid", ["liam", "olivia"])
def test_learners_cannot_record(people, uid):
    assert create(uid, operator=people["olivia"]).status_code == 403
    assert PracticalEvaluation.objects.count() == 0


def test_superadmin_cannot_record_as_evaluator(people):
    response = as_("root", "lakewood").post(URL, body(people["olivia"]), format="json")
    assert response.status_code == 403


def test_operator_must_be_an_active_member_of_the_same_tenant(people):
    for operator in (people["roadrunner"], people["gone"]):
        response = create(operator=operator)
        assert response.status_code == 400
        assert "operatorId" in response.data
    assert create(operator=people["trainer"]).status_code == 400  # self-evaluation
    assert PracticalEvaluation.objects.count() == 0


def test_cross_tenant_staff_cannot_record_for_another_tenant(people):
    response = as_("wile", "lakewood").post(URL, body(people["olivia"]), format="json")
    assert response.status_code == 403
    response = as_("wile").post(URL, body(people["olivia"]), format="json")
    assert response.status_code == 400


# --- create: validation and computed fields ----------------------------------------------


def test_all_nine_skills_are_required_with_valid_results(people):
    short = body(people["olivia"], skills=skills()[:8])
    assert create(payload=short).status_code == 400
    duplicate = body(people["olivia"], skills=skills()[:8] + [skills()[0]])
    assert create(payload=duplicate).status_code == 400
    bad_result = body(people["olivia"], skills=skills(s05="great"))
    assert create(payload=bad_result).status_code == 400
    unknown = body(people["olivia"], skills=skills() + [{"id": "10", "result": "pass", "note": ""}])
    assert create(payload=unknown).status_code == 400
    assert PracticalEvaluation.objects.count() == 0


def test_dates_are_checked(people):
    later_training = body(people["olivia"], trainingDate="2026-11-28")
    assert create(payload=later_training).status_code == 400
    future = body(people["olivia"], trainingDate="2026-01-01", evaluationDate="2099-01-01")
    assert create(payload=future).status_code == 400


@pytest.mark.parametrize("failing", ["needs_practice", "not_observed"])
def test_overall_result_is_computed_by_the_server(people, failing):
    payload = body(people["olivia"], skills=skills(s07=failing), result="pass")
    response = create(payload=payload)
    assert response.status_code == 201
    assert response.data["result"] == "needs_practice"
    assert response.data["skills"][6]["result"] == failing


def test_next_due_is_three_years_and_ignores_the_client(people):
    payload = body(people["olivia"], evaluationDate="2024-02-29", nextEvaluationDue="2099-01-01")
    payload["trainingDate"] = "2024-02-28"
    assert create(payload=payload).data["nextEvaluationDue"] == "2027-02-28"
    assert next_evaluation_due(datetime.date(2026, 11, 27)) == datetime.date(2029, 11, 27)
    assert add_years(datetime.date(2024, 2, 29), 4) == datetime.date(2028, 2, 29)


def test_course_must_belong_to_the_tenant(people, lakewood, acme):
    own = Course.objects.create(tenant=lakewood, title="Forklift operator")
    other = Course.objects.create(tenant=acme, title="Theirs")
    ok = create(operator=people["olivia"], courseId=str(own.pk))
    assert ok.status_code == 201 and ok.data["courseTitle"] == "Forklift operator"
    assert create(operator=people["olivia"], courseId=str(other.pk)).status_code == 400


# --- immutability ------------------------------------------------------------------------


def test_there_is_no_update_or_delete(people):
    evaluation_id = create(operator=people["olivia"]).data["id"]
    client = as_("admin")
    detail = f"{URL}/{evaluation_id}"
    assert client.patch(detail, {"notes": "x"}, format="json").status_code == 405
    assert client.put(detail, body(people["olivia"]), format="json").status_code == 405
    assert client.delete(detail).status_code == 405
    assert PracticalEvaluation.objects.get(pk=evaluation_id).notes == "Smooth on the ramp."


def test_the_model_and_the_database_refuse_changes(people):
    evaluation = PracticalEvaluation.objects.get(pk=create(operator=people["olivia"]).data["id"])
    with pytest.raises(RuntimeError):
        evaluation.save()
    with pytest.raises(RuntimeError):
        evaluation.delete()
    with pytest.raises(Exception, match="immutable"), transaction.atomic():
        PracticalEvaluation.objects.filter(pk=evaluation.pk).update(notes="changed")
    with pytest.raises(Exception, match="immutable"), transaction.atomic():
        PracticalEvaluation.objects.filter(pk=evaluation.pk).delete()


def test_a_correction_supersedes_the_original_once(people):
    first = create(operator=people["olivia"], skills=skills(s03="needs_practice")).data
    fix = create(operator=people["olivia"], supersedesId=first["id"])
    assert fix.status_code == 201
    assert fix.data["supersedesId"] == first["id"]
    original = as_("trainer").get(f"{URL}/{first['id']}").data
    assert original["supersededById"] == fix.data["id"]
    assert original["result"] == "needs_practice"  # unchanged
    again = create(operator=people["olivia"], supersedesId=first["id"])
    assert again.status_code == 400
    wrong_person = create(operator=people["liam"], supersedesId=fix.data["id"])
    assert wrong_person.status_code == 400


# --- reading -----------------------------------------------------------------------------


@pytest.fixture
def records(people):
    a = create(operator=people["olivia"], evaluationDate="2026-11-27").data
    b = create(
        operator=people["olivia"], evaluationDate="2026-11-26", skills=skills(s01="needs_practice")
    ).data
    c = create(operator=people["liam"], trainingDate="2023-01-01", evaluationDate="2023-06-01").data
    d = as_("wile").post(URL, body(people["roadrunner"]), format="json").data
    return {"a": a, "b": b, "c": c, "acme": d}


def ids(response):
    return [row["id"] for row in response.data]


def test_staff_list_the_tenant_with_filters(people, records):
    client = as_("admin")
    assert sorted(ids(client.get(URL))) == sorted(
        [records["a"]["id"], records["b"]["id"], records["c"]["id"]]
    )
    assert ids(client.get(URL, {"operator": str(people["liam"].pk)})) == [records["c"]["id"]]
    assert ids(client.get(URL, {"result": "needs_practice"})) == [records["b"]["id"]]
    assert ids(client.get(URL, {"dueBefore": "2027-01-01"})) == [records["c"]["id"]]
    assert client.get(URL, {"dueBefore": "soon"}).status_code == 400
    assert client.get(URL, {"operator": "nope"}).status_code == 400
    assert client.get(URL, {"result": "great"}).status_code == 400


def test_learner_sees_only_their_own(people, records):
    client = as_("olivia")
    assert ids(client.get(URL)) == [records["a"]["id"], records["b"]["id"]]
    # The operator filter can't widen a learner's view.
    assert ids(client.get(URL, {"operator": str(people["liam"].pk)})) == ids(client.get(URL))
    assert client.get(f"{URL}/{records['a']['id']}").status_code == 200
    assert client.get(f"{URL}/{records['c']['id']}").status_code == 404


def test_other_tenants_records_are_invisible(people, records):
    assert ids(as_("wile").get(URL)) == [records["acme"]["id"]]
    assert as_("wile").get(f"{URL}/{records['a']['id']}").status_code == 404
    assert as_("admin").get(f"{URL}/{records['acme']['id']}").status_code == 404
    assert as_("wile", "lakewood").get(URL).status_code == 403


def test_superadmin_reads_inside_a_tenant(people, records):
    assert len(as_("root", "lakewood").get(URL).data) == 3


def test_anonymous_is_refused():
    assert client_for().get(URL).status_code in (401, 403)


def test_checklist_lists_the_nine_skills_and_truck_types(people):
    data = as_("olivia").get("/api/practical/checklist").data
    assert [s["id"] for s in data["skills"]] == list(SKILL_IDS)
    assert data["skills"][8]["name"] == "Park and shut down"
    assert {"id": "powered_pallet_jack", "label": "Pallet jack (powered)"} in data["truckTypes"]
    assert [r["id"] for r in data["results"]] == ["pass", "needs_practice", "not_observed"]
    assert data["reEvaluationYears"] == 3
