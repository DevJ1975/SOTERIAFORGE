"""Training matrix: positions x courses, auto-enrollment, scheduling and reminders."""

from datetime import date, timedelta

import pytest
from django.core import mail
from django.core.management import call_command
from django.utils import timezone

from apps.accounts.models import Member, Role
from apps.learning.models import Course, Enrollment, PublishStatus
from apps.workforce.models import TrainingAssignment, TrainingNotice
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True, params=["python", "rust"])
def matrix_engine(request, settings):
    """Every training matrix test runs on both rules engines (apps/workforce/rules.py)."""
    if request.param == "rust":
        pytest.importorskip("forge_matrix")
    settings.FORGE_MATRIX_ENGINE = request.param
    return request.param


def as_(uid):
    return client_for(sign_in(uid))


def course(tenant, title, status=PublishStatus.PUBLISHED):
    return Course.objects.create(tenant=tenant, title=title, status=status)


@pytest.fixture
def org(lakewood):
    admin = make_member(lakewood, "admin", Role.TENANT_ADMIN)
    boss = make_member(lakewood, "boss")
    worker = make_member(lakewood, "worker")
    return {
        "admin": admin,
        "boss": boss,
        "worker": worker,
        "onboarding": course(lakewood, "New hire onboarding"),
        "forklift": course(lakewood, "Forklift safety"),
        "loto": course(lakewood, "Lockout/tagout"),
    }


def new_position(name="Forklift Operator"):
    res = as_("admin").post("/api/workforce/positions", {"name": name}, format="json")
    assert res.status_code == 201, res.data
    return res.data["id"]


def require(position_id, course_obj, **rules):
    res = as_("admin").put(
        f"/api/workforce/positions/{position_id}/requirements/{course_obj.pk}",
        rules,
        format="json",
    )
    assert res.status_code == 200, res.data
    return res


def hire(member, position_id, starts_on=None, **extra):
    starts_on = starts_on or timezone.localdate()
    res = as_("admin").put(
        f"/api/workforce/employees/{member.pk}",
        {"positions": [{"positionId": position_id, "startsOn": str(starts_on)}], **extra},
        format="json",
    )
    assert res.status_code == 200, res.data
    return res.data


def enrolled(member):
    return set(Enrollment.objects.filter(member=member).values_list("course__title", flat=True))


# --- matrix --------------------------------------------------------------------


def test_matrix_lists_positions_courses_and_ticked_cells(org):
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=30, refresherMonths=36)
    data = as_("admin").get("/api/workforce/matrix").data
    assert [p["name"] for p in data["positions"]] == ["Forklift Operator"]
    assert {c["title"] for c in data["courses"]} == {
        "New hire onboarding",
        "Forklift safety",
        "Lockout/tagout",
    }
    assert data["requirements"] == [
        {
            "positionId": pos,
            "courseId": str(org["forklift"].pk),
            "onboarding": False,
            "startOffsetDays": 0,
            "dueWithinDays": 30,
            "refresherMonths": 36,
        }
    ]


def test_only_tenant_admins_change_the_matrix(org):
    make_member(org["admin"].tenant, "teacher", Role.INSTRUCTOR)
    assert as_("teacher").get("/api/workforce/matrix").status_code == 200
    res = as_("teacher").post("/api/workforce/positions", {"name": "X"}, format="json")
    assert res.status_code == 403
    assert as_("worker").get("/api/workforce/matrix").status_code == 403


def test_duplicate_position_names_are_refused(org):
    new_position("Welder")
    res = as_("admin").post("/api/workforce/positions", {"name": "welder"}, format="json")
    assert res.status_code == 400


def test_module_switched_off_blocks_the_api(org, lakewood):
    lakewood.modules = ["courses"]
    lakewood.save()
    assert as_("admin").get("/api/workforce/matrix").status_code == 403


# --- assigning a position --------------------------------------------------------


def test_new_hire_gets_required_courses_including_onboarding(org):
    pos = new_position()
    require(pos, org["onboarding"], onboarding=True, dueWithinDays=7)
    require(pos, org["forklift"], dueWithinDays=30)
    data = hire(org["worker"], pos, supervisorId=str(org["boss"].pk))
    assert data["sync"]["enrolled"] == 2
    assert enrolled(org["worker"]) == {"New hire onboarding", "Forklift safety"}
    e = Enrollment.objects.get(member=org["worker"], course=org["onboarding"])
    assert timezone.localtime(e.due_at).date() == timezone.localdate() + timedelta(days=7)
    assert data["training"][0]["onboarding"] is True  # onboarding listed first
    assert data["employee"]["supervisorId"] == str(org["boss"].pk)


def test_future_start_is_scheduled_then_unlocked_by_the_daily_job(org):
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=14)
    start = timezone.localdate() + timedelta(days=10)
    data = hire(org["worker"], pos, starts_on=start)
    assert data["sync"]["scheduled"] == 1
    assert enrolled(org["worker"]) == set()
    assert data["training"][0]["state"] == "scheduled"

    call_command("run_training_matrix", date=str(start - timedelta(days=1)), no_email=True)
    assert enrolled(org["worker"]) == set()
    call_command("run_training_matrix", date=str(start), no_email=True)
    assert enrolled(org["worker"]) == {"Forklift safety"}


def test_start_offset_schedules_a_course_later(org):
    pos = new_position()
    require(pos, org["loto"], startOffsetDays=30, dueWithinDays=14)
    data = hire(org["worker"], pos)
    item = data["training"][0]
    assert item["availableOn"] == str(timezone.localdate() + timedelta(days=30))
    assert item["dueOn"] == str(timezone.localdate() + timedelta(days=44))
    assert enrolled(org["worker"]) == set()


def test_unpublished_course_waits_until_published(org):
    draft = course(org["admin"].tenant, "Draft course", PublishStatus.DRAFT)
    pos = new_position()
    require(pos, draft)
    hire(org["worker"], pos)
    assert enrolled(org["worker"]) == set()
    draft.status = PublishStatus.PUBLISHED
    draft.save()
    call_command("run_training_matrix", no_email=True)
    assert enrolled(org["worker"]) == {"Draft course"}


def test_existing_enrollment_is_reused_and_due_only_moves_earlier(org):
    Enrollment.objects.create(
        tenant=org["admin"].tenant, course=org["forklift"], member=org["worker"], progress_pct=40
    )
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=5)
    hire(org["worker"], pos)
    e = Enrollment.objects.get(member=org["worker"], course=org["forklift"])
    assert e.progress_pct == 40 and e.due_at is not None


# --- changes -----------------------------------------------------------------------


def test_new_requirement_reaches_everyone_in_the_position(org):
    pos = new_position()
    hire(org["worker"], pos)
    require(pos, org["loto"])
    assert enrolled(org["worker"]) == {"Lockout/tagout"}


def test_removed_requirement_withdraws_unstarted_and_keeps_started(org):
    pos = new_position()
    require(pos, org["forklift"])
    require(pos, org["loto"])
    hire(org["worker"], pos)
    started = Enrollment.objects.get(member=org["worker"], course=org["loto"])
    started.progress_pct = 50
    started.save()

    for c in (org["forklift"], org["loto"]):
        res = as_("admin").delete(f"/api/workforce/positions/{pos}/requirements/{c.pk}")
        assert res.status_code == 204
    assert enrolled(org["worker"]) == {"Lockout/tagout"}
    kept = TrainingAssignment.objects.get(member=org["worker"])
    assert kept.status == TrainingAssignment.Status.NOT_REQUIRED


def test_changing_position_swaps_training(org):
    operator = new_position("Operator")
    lead = new_position("Lead")
    require(operator, org["forklift"])
    require(lead, org["loto"])
    hire(org["worker"], operator)
    hire(org["worker"], lead)
    assert enrolled(org["worker"]) == {"Lockout/tagout"}
    detail = as_("admin").get(f"/api/workforce/employees/{org['worker'].pk}").data
    assert [p["positionId"] for p in detail["employee"]["positions"]] == [lead]


def test_position_held_by_people_cannot_be_deleted(org):
    pos = new_position()
    hire(org["worker"], pos)
    assert as_("admin").delete(f"/api/workforce/positions/{pos}").status_code == 409


# --- compliance and team report ---------------------------------------------------------


def test_compliance_grid_shows_overdue(org):
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=3)
    hire(org["worker"], pos, starts_on=timezone.localdate() - timedelta(days=10))
    data = as_("admin").get("/api/workforce/compliance").data
    assert data["rows"][0]["name"] == org["worker"].label
    assert data["rows"][0]["cells"][0]["state"] == "overdue"
    assert data["totals"] == {"overdue": 1}


def test_supervisor_prints_their_team_list(org):
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=3)
    hire(org["worker"], pos, supervisorId=str(org["boss"].pk))
    mine = as_("boss").get("/api/workforce/my-team")
    assert mine.status_code == 200
    assert mine.data["supervisorName"] == org["boss"].label
    assert [m["name"] for m in mine.data["members"]] == [org["worker"].label]
    assert mine.data["members"][0]["items"][0]["state"] == "due_soon"
    # The worker has no team.
    assert as_("worker").get("/api/workforce/my-team").data["members"] == []
    # Admins can print any supervisor's list.
    res = as_("admin").get(f"/api/workforce/team-report?supervisor={org['boss'].pk}")
    assert res.data["members"][0]["name"] == org["worker"].label


# --- reminders -------------------------------------------------------------------------


def run_on(day):
    call_command("run_training_matrix", date=str(day))


def test_employee_reminded_before_due_and_supervisor_copied_when_overdue(org):
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=10)
    today = timezone.localdate()
    hire(org["worker"], pos, supervisorId=str(org["boss"].pk))
    due = today + timedelta(days=10)

    run_on(due - timedelta(days=7))
    assert [m.to for m in mail.outbox] == [["worker@example.com"]]
    run_on(due - timedelta(days=7))  # same day again: nothing new
    assert len(mail.outbox) == 1

    run_on(due - timedelta(days=1))
    assert len(mail.outbox) == 2

    mail.outbox.clear()
    run_on(due + timedelta(days=1))
<<<<<<< HEAD
    # When that day is a Monday the admins' weekly digest goes out too; leave it aside.
=======
    # When that day is a Monday the admins' weekly digest goes out too; leave it out here.
>>>>>>> origin/claude/project-thread-qwiohu
    notices = [m for m in mail.outbox if not m.subject.startswith("Overdue training this week")]
    assert sorted(m.to[0] for m in notices) == ["boss@example.com", "worker@example.com"]
    assert "Overdue" in notices[0].subject


def test_no_email_employee_routes_everything_to_supervisor(org, lakewood):
    pin_only = Member.objects.create(tenant=lakewood, username="emp1001", display_name="Sam")
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=7)
    hire(pin_only, pos, supervisorId=str(org["boss"].pk))
    run_on(timezone.localdate())
    assert [m.to for m in mail.outbox] == [["boss@example.com"]]
    assert "Sam's required training" in mail.outbox[0].body


def test_route_can_be_forced_to_supervisor(org):
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=7)
    hire(org["worker"], pos, supervisorId=str(org["boss"].pk), notifyRoute="supervisor")
    run_on(timezone.localdate())
    assert [m.to for m in mail.outbox] == [["boss@example.com"]]


def test_finished_training_sends_nothing(org):
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=7)
    hire(org["worker"], pos, supervisorId=str(org["boss"].pk))
    Enrollment.objects.filter(member=org["worker"]).update(
        completed_at=timezone.now(), progress_pct=100
    )
    run_on(timezone.localdate() + timedelta(days=30))
    assert mail.outbox == []


def test_expiring_certification_reminds(org):
    pos = new_position()
    require(pos, org["forklift"], refresherMonths=12)
    hire(org["worker"], pos)
    done = timezone.now() - timedelta(days=350)
    Enrollment.objects.filter(member=org["worker"]).update(completed_at=done, progress_pct=100)
    run_on(timezone.localdate())
    assert len(mail.outbox) == 1 and "Refresher" in mail.outbox[0].subject


def test_admin_digest_on_mondays(org):
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=1)
    hire(org["worker"], pos, starts_on=timezone.localdate() - timedelta(days=20))
    today = timezone.localdate()
    monday = today + timedelta(days=(7 - today.weekday()) % 7)
    run_on(monday)
    digests = TrainingNotice.objects.filter(kind="digest")
    assert digests.count() == 1 and digests.get().recipient == org["admin"]


def test_settings_round_trip(org):
    res = as_("admin").put(
        "/api/workforce/settings",
        {
            "notifyEmployee": True,
            "notifySupervisor": "always",
            "adminDigest": False,
            "remindDaysBefore": [14, 3],
        },
        format="json",
    )
    assert res.status_code == 200, res.data
    assert as_("admin").get("/api/workforce/settings").data["remindDaysBefore"] == [14, 3]


# --- isolation -------------------------------------------------------------------------


def test_other_tenants_cannot_see_or_use_positions(org, acme):
    pos = new_position()
    make_member(acme, "acme-admin", Role.TENANT_ADMIN)
    other = as_("acme-admin")
    assert other.get("/api/workforce/positions").data == []
    res = other.put(
        f"/api/workforce/positions/{pos}/requirements/{org['forklift'].pk}", {}, format="json"
    )
    assert res.status_code == 404
    res = other.put(f"/api/workforce/employees/{org['worker'].pk}", {}, format="json")
    assert res.status_code == 404


def test_supervisor_must_be_in_the_same_tenant(org, acme):
    outsider = make_member(acme, "outsider")
    res = as_("admin").put(
        f"/api/workforce/employees/{org['worker'].pk}",
        {"supervisorId": str(outsider.pk)},
        format="json",
    )
    assert res.status_code == 400


def test_dates_helper():
    from apps.workforce.services import add_months

    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2026, 12, 15), 12) == date(2027, 12, 15)


# --- refresher retakes -------------------------------------------------------------------


def _finish(member, course_obj, when):
    from apps.learning.models import Lesson, LessonProgress

    e = Enrollment.objects.get(member=member, course=course_obj)
    for lesson in Lesson.objects.filter(module__course=course_obj):
        LessonProgress.objects.update_or_create(
            enrollment=e,
            lesson=lesson,
            defaults={"tenant": e.tenant, "completed_at": when, "score": 90},
        )
    e.completed_at = when
    e.progress_pct = 100
    e.save()
    return e


@pytest.fixture
def quiz_course(org):
    from tests.content import build_course

    return build_course(org["admin"].tenant, org["admin"], max_attempts=1)


def test_refresher_reopens_the_course_and_allows_a_retake(org, quiz_course):
    from apps.learning.models import CompletionRecord
    from tests.content import PASSING

    pos = new_position()
    require(pos, quiz_course.course, refresherMonths=12)
    hire(org["worker"], pos, supervisorId=str(org["boss"].pk))
    worker = as_("worker")
    first = worker.post(
        f"/api/lessons/{quiz_course.exam.pk}/attempts", {"responses": PASSING}, format="json"
    )
    assert first.status_code == 200 and first.data["attemptsRemaining"] == 0
    _finish(org["worker"], quiz_course.course, timezone.now() - timedelta(days=345))

    # Still more than 30 days from expiry: nothing happens.
    call_command(
        "run_training_matrix", date=str(timezone.localdate() - timedelta(days=30)), no_email=True
    )
    assert Enrollment.objects.get(member=org["worker"]).cycle == 1

    run_on(timezone.localdate())
    e = Enrollment.objects.get(member=org["worker"])
    assert e.cycle == 2 and e.completed_at is None and e.progress_pct == 0
    record = CompletionRecord.objects.get(enrollment=e)
    assert record.cycle == 1 and len(record.lessons) == 3
    training = TrainingAssignment.objects.get(member=org["worker"])
    assert training.refresher_due_on is not None
    assert timezone.localtime(e.due_at).date() == training.refresher_due_on
    assert [m.subject for m in mail.outbox] == [f"Refresher open: {quiz_course.course.title}"]

    # The quiz's single attempt is available again in the new cycle.
    again = worker.post(
        f"/api/lessons/{quiz_course.exam.pk}/attempts", {"responses": PASSING}, format="json"
    )
    assert again.status_code == 200, again.data
    assert again.data["attemptsUsed"] == 1

    detail = as_("admin").get(f"/api/workforce/employees/{org['worker'].pk}").data
    assert detail["training"][0]["cycle"] == 2
    assert detail["training"][0]["state"] in ("in_progress", "not_started")


def test_admin_can_start_a_retake_now(org, quiz_course):
    pos = new_position()
    require(pos, quiz_course.course)
    hire(org["worker"], pos)
    url = f"/api/workforce/employees/{org['worker'].pk}/retake/{quiz_course.course.pk}"
    assert as_("admin").post(url, {}, format="json").status_code == 409  # not finished yet
    _finish(org["worker"], quiz_course.course, timezone.now())
    res = as_("admin").post(url, {"dueWithinDays": 14}, format="json")
    assert res.status_code == 200, res.data
    item = res.data["training"][0]
    assert item["cycle"] == 2
    assert item["dueOn"] == str(timezone.localdate() + timedelta(days=14))
    teacher = make_member(org["admin"].tenant, "teacher", Role.INSTRUCTOR)
    assert teacher
    assert as_("teacher").post(url, {}, format="json").status_code == 403
