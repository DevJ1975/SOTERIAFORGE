"""`POST /api/sync/batch`: the learner app's offline queue (apps/learning/sync.py)."""

import time
import uuid

import pytest

from apps.accounts.models import Role
from apps.audit.models import AuditEntry
from apps.learning.models import Enrollment, LessonProgress, SyncReceipt
from apps.tenants.models import Tenant
from conftest import client_for, make_member, sign_in
from tests.content import build_course

forge_sync = pytest.importorskip("forge_sync")

pytestmark = pytest.mark.django_db

MIN = 60_000


@pytest.fixture
def content(lakewood):
    teacher = make_member(lakewood, "teacher", Role.INSTRUCTOR)
    make_member(lakewood, "learner")
    return build_course(lakewood, teacher)


def as_(uid):
    return client_for(sign_in(uid))


def now_ms():
    return int(time.time() * 1000)


def item(kind, lesson, payload=None, *, at=None, item_id=None):
    return {
        "id": item_id or str(uuid.uuid4()),
        "kind": kind,
        "lessonId": str(lesson.pk),
        "recordedAt": at if at is not None else now_ms() - 5 * MIN,
        "payload": payload if payload is not None else {},
    }


def sync(items, uid="learner"):
    return as_(uid).post("/api/sync/batch", {"items": items}, format="json")


def statuses(res):
    return [r["status"] for r in res.json()["results"]]


def test_an_offline_completion_counts_once_with_xp(content):
    as_("learner").post(f"/api/courses/{content.course.pk}/enroll")
    done = item("completion", content.video, {"score": 90})
    first = sync([done])
    assert first.status_code == 200
    assert first.json()["protocol"] == forge_sync.PROTOCOL_VERSION
    assert statuses(first) == ["accept"]
    assert sync([done]).json()["results"] == [{"id": done["id"], "status": "duplicate"}]

    progress = LessonProgress.objects.get(lesson=content.video)
    assert progress.completed_at is not None
    assert progress.sync_state["completedAt"] == done["recordedAt"]
    assert AuditEntry.objects.filter(action="learning.lesson.completed").count() == 1
    assert AuditEntry.objects.filter(action="learning.sync.applied").count() == 1
    assert Enrollment.objects.get().progress_pct > 0


def test_progress_and_bookmarks_combine_in_any_order(content):
    as_("learner").post(f"/api/courses/{content.course.pk}/enroll")
    t = now_ms() - 10 * MIN
    res = sync(
        [
            item("progress", content.video, {"percent": 70}, at=t),
            item("bookmark", content.video, {"position": 9}, at=t + MIN),
            item("progress", content.video, {"percent": 30}, at=t + 2 * MIN),
            item("bookmark", content.video, {"position": 2}, at=t - MIN),
        ]
    )
    assert statuses(res) == ["accept"] * 4
    state = LessonProgress.objects.get(lesson=content.video).sync_state
    assert state["percent"] == 70
    assert state["position"] == 9


def test_rules_reject_bad_items_without_failing_the_batch(content):
    as_("learner").post(f"/api/courses/{content.course.pk}/enroll")
    good = item("progress", content.video, {"percent": 10})
    res = sync(
        [
            item("progress", content.video, {"percent": 500}),
            item("completion", content.video, at=now_ms() + 60 * MIN),
            {"id": "nope", "kind": "teleport"},
            good,
        ]
    )
    results = res.json()["results"]
    assert [r["status"] for r in results] == ["reject", "reject", "reject", "accept"]
    assert [r.get("code") for r in results[:3]] == ["badPayload", "clockAhead", "badPayload"]
    assert SyncReceipt.objects.count() == 1


def test_old_items_still_count_but_are_flagged(content):
    as_("learner").post(f"/api/courses/{content.course.pk}/enroll")
    res = sync([item("progress", content.video, {"percent": 50}, at=now_ms() - 30 * 24 * 60 * MIN)])
    assert res.json()["results"][0]["flags"] == ["stale"]
    assert SyncReceipt.objects.get().flags == ["stale"]


def test_a_quiz_lesson_cannot_be_completed_from_the_queue(content):
    as_("learner").post(f"/api/courses/{content.course.pk}/enroll")
    res = sync([item("completion", content.checked)])
    assert res.json()["results"][0]["code"] == "notAllowed"
    assert not LessonProgress.objects.filter(
        lesson=content.checked, completed_at__isnull=False
    ).exists()
    assert not SyncReceipt.objects.exists()


def test_needs_an_enrollment(content):
    res = sync([item("completion", content.video)])
    assert res.json()["results"][0]["code"] == "notAllowed"


def test_another_tenants_lesson_is_not_found(content, acme):
    other = build_course(acme, make_member(acme, "acme-teacher", Role.INSTRUCTOR))
    res = sync([item("completion", other.video)])
    assert res.json()["results"][0] == {
        "id": res.json()["results"][0]["id"],
        "status": "reject",
        "code": "notAllowed",
        "message": "That lesson isn't available.",
    }


def test_item_ids_are_per_learner(content, lakewood):
    make_member(lakewood, "peer")
    for uid in ("learner", "peer"):
        as_(uid).post(f"/api/courses/{content.course.pk}/enroll")
    shared = str(uuid.uuid4())
    assert statuses(sync([item("progress", content.video, {"percent": 5}, item_id=shared)])) == [
        "accept"
    ]
    assert statuses(
        sync([item("progress", content.video, {"percent": 5}, item_id=shared)], "peer")
    ) == ["accept"]


def test_needs_sign_in():
    assert client_for().post("/api/sync/batch", {"items": []}, format="json").status_code in (
        401,
        403,
    )


def test_answers_503_without_the_rust_module(content, monkeypatch):
    from apps.learning import sync as sync_view

    monkeypatch.setattr(sync_view, "forge_sync", None)
    assert sync([]).status_code == 503


def test_receipts_are_tenant_isolated(content):
    assert Tenant.objects.filter(pk="lakewood").exists()
    # Row-level security covers the new table like every tenant-owned one.
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(
            "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = %s",
            ["learning_syncreceipt"],
        )
        assert cur.fetchone() == (True, True)


def test_the_learners_data_export_lists_their_offline_sync(content):
    as_("learner").post(f"/api/courses/{content.course.pk}/enroll")
    done = item("completion", content.video)
    assert statuses(sync([done])) == ["accept"]
    member = SyncReceipt.objects.get().member
    exported = as_("learner").get(f"/api/members/{member.pk}/export").json()
    assert [r["item_id"] for r in exported["offlineSync"]] == [done["id"]]
    assert exported["lessonProgress"][0]["sync_state"]["completedAt"] == done["recordedAt"]
