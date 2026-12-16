"""Training matrix edge cases: the end-to-end business-logic review of 2026-12-10.

Each test names the situation a safety manager would run into. Every one runs on both
rules engines (Rust `forge_matrix` and the Python copy).
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.core import mail
from django.core.management import call_command
from django.utils import timezone

from apps.accounts.models import Member, Role
from apps.learning.models import Course, Enrollment, PublishStatus
from apps.workforce import rules, services
from apps.workforce.models import PositionAssignment, TrainingAssignment, TrainingNotice
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True, params=["python", "rust"])
def matrix_engine(request, settings):
    if request.param == "rust":
        pytest.importorskip("forge_matrix")
    settings.FORGE_MATRIX_ENGINE = request.param
    return request.param


def as_(uid):
    return client_for(sign_in(uid))


def course(tenant, title):
    return Course.objects.create(tenant=tenant, title=title, status=PublishStatus.PUBLISHED)


@pytest.fixture
def org(lakewood):
    return {
        "tenant": lakewood,
        "admin": make_member(lakewood, "admin", Role.TENANT_ADMIN),
        "boss": make_member(lakewood, "boss"),
        "worker": make_member(lakewood, "worker"),
        "forklift": course(lakewood, "Forklift safety"),
        "loto": course(lakewood, "Lockout/tagout"),
    }


def new_position(name="Forklift Operator", admin="admin"):
    res = as_(admin).post("/api/workforce/positions", {"name": name}, format="json")
    assert res.status_code == 201, res.data
    return res.data["id"]


def require(position_id, course_obj, admin="admin", **rules_):
    res = as_(admin).put(
        f"/api/workforce/positions/{position_id}/requirements/{course_obj.pk}",
        rules_,
        format="json",
    )
    assert res.status_code == 200, res.data


def set_positions(member, holdings, admin="admin", **extra):
    res = as_(admin).put(
        f"/api/workforce/employees/{member.pk}",
        {
            "positions": [{"positionId": p, "startsOn": str(s)} for p, s in holdings],
            **extra,
        },
        format="json",
    )
    assert res.status_code == 200, res.data
    return res.data


def hire(member, position_id, starts_on=None, admin="admin", **extra):
    return set_positions(
        member, [(position_id, starts_on or timezone.localdate())], admin=admin, **extra
    )


def run_on(day, **opts):
    call_command("run_training_matrix", date=str(day), **opts)


def notices(exclude_digest=True):
    return [
        m
        for m in mail.outbox
        if not (exclude_digest and m.subject.startswith("Overdue training this week"))
    ]


def finish(member, course_obj, when):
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


def at_noon(day: date) -> datetime:
    return timezone.make_aware(datetime(day.year, day.month, day.day, 12))


# --- refresher notice dedupe (the known quirk) --------------------------------------


def test_two_employees_with_the_same_refresher_date_both_get_the_notice(org, lakewood):
    """Was: the dedupe looked only at `:refresher:<date>:c<cycle>`, so the second
    employee's notice counted as already sent."""
    second = make_member(lakewood, "second")
    pos = new_position()
    require(pos, org["forklift"], refresherMonths=12)
    hire(org["worker"], pos)
    hire(second, pos)
    done = timezone.now() - timedelta(days=345)
    for m in (org["worker"], second):
        finish(m, org["forklift"], done)

    run_on(timezone.localdate())
    refreshers = sorted(m.to[0] for m in notices() if m.subject.startswith("Refresher open"))
    assert refreshers == ["second@example.com", "worker@example.com"]


def test_another_tenants_refresher_notice_does_not_suppress_ours(org, acme):
    pos = new_position()
    require(pos, org["forklift"], refresherMonths=12)
    hire(org["worker"], pos)
    done = timezone.now() - timedelta(days=345)
    finish(org["worker"], org["forklift"], done)
    today = timezone.localdate()
    expiry = rules.add_months(timezone.localtime(done).date(), 12)
    suffix = f"{max(expiry, today + timedelta(days=7))}:c2"
    stranger = make_member(acme, "stranger")
    TrainingNotice.objects.create(
        tenant=acme, recipient=stranger, kind="refresher", key=f"emp:x:y:refresher:{suffix}"
    )

    run_on(today)
    assert [m.to[0] for m in notices()] == ["worker@example.com"]


def test_refresher_notice_goes_out_once_per_cycle(org):
    pos = new_position()
    require(pos, org["forklift"], refresherMonths=12)
    hire(org["worker"], pos)
    finish(org["worker"], org["forklift"], timezone.now() - timedelta(days=345))
    today = timezone.localdate()
    run_on(today)
    run_on(today + timedelta(days=1))
    assert [m.subject for m in notices()] == ["Refresher open: Forklift safety"]


# --- refresher reopen window ----------------------------------------------------------


def test_reopen_waits_until_thirty_days_before_expiry(org):
    pos = new_position()
    require(pos, org["forklift"], refresherMonths=12)
    hire(org["worker"], pos)
    completed = date(2027, 3, 1)
    finish(org["worker"], org["forklift"], at_noon(completed))
    expiry = date(2028, 3, 1)
    run_on(expiry - timedelta(days=31), no_email=True)
    assert Enrollment.objects.get(member=org["worker"]).cycle == 1
    run_on(expiry - timedelta(days=30), no_email=True)
    e = Enrollment.objects.get(member=org["worker"])
    assert e.cycle == 2
    assert TrainingAssignment.objects.get(member=org["worker"]).refresher_due_on == expiry


def test_short_refresher_period_does_not_reopen_the_day_it_is_finished(org):
    """Was: a 1-month refresher finished on Feb 1 expires Mar 1, 28 days later, which is
    inside the 30-day reopen window, so the course reopened the moment it was done."""
    pos = new_position()
    require(pos, org["forklift"], refresherMonths=1)
    hire(org["worker"], pos)
    finish(org["worker"], org["forklift"], at_noon(date(2027, 2, 1)))
    run_on(date(2027, 2, 1), no_email=True)
    run_on(date(2027, 2, 2), no_email=True)
    assert Enrollment.objects.get(member=org["worker"]).cycle == 1
    # It still reopens ahead of the expiry: half the period (14 days) before Mar 1.
    run_on(date(2027, 2, 15), no_email=True)
    assert Enrollment.objects.get(member=org["worker"]).cycle == 2


def test_already_expired_certification_gets_a_week_not_a_past_due_date(org):
    pos = new_position()
    require(pos, org["forklift"], refresherMonths=12)
    hire(org["worker"], pos)
    finish(org["worker"], org["forklift"], timezone.now() - timedelta(days=500))
    today = timezone.localdate()
    run_on(today, no_email=True)
    training = TrainingAssignment.objects.get(member=org["worker"])
    assert training.refresher_due_on == today + timedelta(days=7)


def test_finished_retake_stops_showing_the_old_refresher_due_date(org):
    pos = new_position()
    require(pos, org["forklift"], refresherMonths=12, dueWithinDays=30)
    hire(org["worker"], pos)
    finish(org["worker"], org["forklift"], timezone.now() - timedelta(days=345))
    today = timezone.localdate()
    run_on(today, no_email=True)
    assert TrainingAssignment.objects.get(member=org["worker"]).refresher_due_on
    finish(org["worker"], org["forklift"], timezone.now())
    run_on(today, no_email=True)
    training = TrainingAssignment.objects.get(member=org["worker"])
    assert training.refresher_due_on is None
    detail = as_("admin").get(f"/api/workforce/employees/{org['worker'].pk}").data
    item = detail["training"][0]
    assert item["state"] == "completed"
    assert item["expiresOn"] == str(rules.add_months(today, 12))


# --- leap years -------------------------------------------------------------------------


def test_leap_day_certification_expires_on_feb_28(org):
    pos = new_position()
    require(pos, org["forklift"], refresherMonths=12)
    hire(org["worker"], pos)
    finish(org["worker"], org["forklift"], at_noon(date(2028, 2, 29)))
    training = TrainingAssignment.objects.select_related("enrollment").get(member=org["worker"])
    assert services.expires_on(training) == date(2029, 2, 28)
    assert services.state_of(training, date(2029, 2, 27)) == "expiring"
    assert services.state_of(training, date(2029, 2, 28)) == "expired"


def test_three_year_refresher_across_a_leap_year(org):
    assert rules.add_months(date(2027, 2, 28), 36) == date(2030, 2, 28)
    assert rules.add_months(date(2028, 2, 29), 36) == date(2031, 2, 28)
    assert rules.add_months(date(2028, 2, 29), 48) == date(2032, 2, 29)
    assert rules.schedule(date(2028, 2, 28), 1, 30) == (date(2028, 2, 29), date(2028, 3, 30))


# --- time zones and DST -------------------------------------------------------------------


def test_completion_late_in_the_evening_counts_on_the_local_day(org, settings):
    settings.TIME_ZONE = "America/Los_Angeles"
    pos = new_position()
    require(pos, org["forklift"], refresherMonths=12)
    hire(org["worker"], pos)
    # 9:30 pm in Los Angeles on Feb 28 is already Mar 1 in UTC.
    late = datetime(2027, 2, 28, 21, 30, tzinfo=ZoneInfo("America/Los_Angeles"))
    finish(org["worker"], org["forklift"], late)
    training = TrainingAssignment.objects.select_related("enrollment").get(member=org["worker"])
    assert services.expires_on(training) == date(2028, 2, 28)


def test_due_date_end_of_day_survives_dst_changes(settings):
    settings.TIME_ZONE = "America/New_York"
    for day in (date(2027, 3, 14), date(2027, 11, 7)):  # spring forward, fall back
        end = services.end_of_day(day)
        assert timezone.localtime(end).date() == day
        assert timezone.localtime(end + timedelta(seconds=1)).date() == day + timedelta(days=1)


# --- multiple positions, changing and removing ------------------------------------------


def test_most_urgent_reminder_wins_when_two_positions_need_the_same_course(org):
    """Was: the first requirement (by unlock date) decided the notice, so a 'due in 6
    days' reminder went out and the overdue one (and the supervisor copy) never did."""
    early = new_position("Operator")
    late = new_position("Loader")
    require(early, org["forklift"], dueWithinDays=16)
    require(late, org["forklift"], dueWithinDays=3)
    today = timezone.localdate()
    set_positions(
        org["worker"],
        [(early, today - timedelta(days=10)), (late, today - timedelta(days=5))],
        supervisorId=str(org["boss"].pk),
    )
    run_on(today)
    sent = notices()
    assert sorted(m.to[0] for m in sent) == ["boss@example.com", "worker@example.com"]
    assert all(m.subject.startswith("Overdue") for m in sent)


def test_changing_position_keeps_the_shared_course_and_its_progress_trail(org):
    """Was: the old position's training was withdrawn before the new one was set up, so
    an unstarted course both positions require was deleted and created again."""
    operator = new_position("Operator")
    lead = new_position("Lead")
    require(operator, org["forklift"], dueWithinDays=10)
    require(lead, org["forklift"], dueWithinDays=30)
    hire(org["worker"], operator)
    before = Enrollment.objects.get(member=org["worker"])
    hire(org["worker"], lead)
    after = Enrollment.objects.get(member=org["worker"])
    assert after.pk == before.pk
    # The due date follows the position they now hold.
    assert timezone.localtime(after.due_at).date() == timezone.localdate() + timedelta(days=30)


def test_moving_a_start_date_moves_the_enrollment_due_date(org):
    """Was: the due date on the enrollment only ever moved earlier, so the learner and
    the client report kept the old date while the matrix showed the new one."""
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=10)
    today = timezone.localdate()
    hire(org["worker"], pos, starts_on=today - timedelta(days=5))
    e = Enrollment.objects.get(member=org["worker"])
    assert timezone.localtime(e.due_at).date() == today + timedelta(days=5)
    hire(org["worker"], pos, starts_on=today)
    e.refresh_from_db()
    assert timezone.localtime(e.due_at).date() == today + timedelta(days=10)


def test_hand_assigned_due_date_is_never_pushed_later(org):
    Enrollment.objects.create(
        tenant=org["tenant"],
        course=org["forklift"],
        member=org["worker"],
        due_at=services.end_of_day(timezone.localdate() + timedelta(days=2)),
    )
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=30)
    hire(org["worker"], pos)
    e = Enrollment.objects.get(member=org["worker"])
    assert timezone.localtime(e.due_at).date() == timezone.localdate() + timedelta(days=2)


def test_dropping_a_future_position_withdraws_training_already_unlocked(org):
    """Was: a position whose start was moved into the future was deleted outright when
    dropped, and its unstarted enrollment was left behind with nothing requiring it."""
    pos = new_position()
    require(pos, org["forklift"])
    today = timezone.localdate()
    hire(org["worker"], pos)
    assert Enrollment.objects.filter(member=org["worker"]).exists()
    hire(org["worker"], pos, starts_on=today + timedelta(days=10))
    set_positions(org["worker"], [])
    assert not Enrollment.objects.filter(member=org["worker"]).exists()
    assert not TrainingAssignment.objects.filter(member=org["worker"]).exists()


def test_dropping_a_future_position_keeps_started_training_as_history(org):
    pos = new_position()
    require(pos, org["forklift"])
    hire(org["worker"], pos)
    Enrollment.objects.filter(member=org["worker"]).update(progress_pct=40)
    hire(org["worker"], pos, starts_on=timezone.localdate() + timedelta(days=10))
    set_positions(org["worker"], [])
    assert Enrollment.objects.filter(member=org["worker"]).exists()
    kept = TrainingAssignment.objects.get(member=org["worker"])
    assert kept.status == TrainingAssignment.Status.NOT_REQUIRED


def test_requirement_removed_and_added_back_picks_up_where_they_left_off(org):
    pos = new_position()
    require(pos, org["forklift"])
    hire(org["worker"], pos)
    Enrollment.objects.filter(member=org["worker"]).update(progress_pct=60)
    as_("admin").delete(f"/api/workforce/positions/{pos}/requirements/{org['forklift'].pk}")
    require(pos, org["forklift"], dueWithinDays=14)
    training = TrainingAssignment.objects.get(member=org["worker"])
    assert training.status == TrainingAssignment.Status.ACTIVE
    assert training.enrollment.progress_pct == 60


def test_inactive_position_withdraws_and_reactivating_restores(org):
    pos = new_position()
    require(pos, org["forklift"])
    hire(org["worker"], pos)
    as_("admin").patch(f"/api/workforce/positions/{pos}", {"active": False}, format="json")
    assert not Enrollment.objects.filter(member=org["worker"]).exists()
    as_("admin").patch(f"/api/workforce/positions/{pos}", {"active": True}, format="json")
    assert Enrollment.objects.filter(member=org["worker"]).exists()


def test_rehire_into_the_same_position_on_the_day_it_ended(org):
    pos = new_position()
    require(pos, org["forklift"])
    hire(org["worker"], pos)
    Enrollment.objects.filter(member=org["worker"]).update(progress_pct=30)
    set_positions(org["worker"], [])
    hire(org["worker"], pos)
    assert PositionAssignment.objects.filter(member=org["worker"]).count() == 2
    open_training = TrainingAssignment.objects.get(
        member=org["worker"], status=TrainingAssignment.Status.ACTIVE
    )
    assert open_training.enrollment.progress_pct == 30


# --- due windows --------------------------------------------------------------------------


def test_late_hire_inside_the_window_gets_one_catch_up_reminder(org):
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=3)
    hire(org["worker"], pos)
    today = timezone.localdate()
    run_on(today)
    run_on(today + timedelta(days=1))
    assert [m.subject for m in notices()] == [
        f"Training due {today + timedelta(days=3):%b %-d}: Forklift safety"
    ]
    run_on(today + timedelta(days=2))  # one day left: the 1-day reminder
    assert len(notices()) == 2


def test_overdue_reminder_repeats_weekly(org):
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=1)
    today = timezone.localdate()
    hire(org["worker"], pos, starts_on=today - timedelta(days=2))
    for n in range(0, 15):
        run_on(today + timedelta(days=n))
    overdue = [m for m in notices() if m.subject.startswith("Overdue")]
    assert len(overdue) == 3  # weeks 0, 1 and 2


# --- notification routing --------------------------------------------------------------------


def test_pin_only_staff_set_to_employee_route_still_reach_the_supervisor(org, lakewood):
    """Was: forcing the route to 'employee' for someone with no email meant nobody was
    told until the training was overdue."""
    pin_only = Member.objects.create(tenant=lakewood, username="emp2002", display_name="Pat")
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=7)
    hire(pin_only, pos, supervisorId=str(org["boss"].pk), notifyRoute="employee")
    run_on(timezone.localdate())
    assert [m.to for m in notices()] == [["boss@example.com"]]


def test_deactivated_supervisor_means_the_employee_is_told_directly(org):
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=7)
    hire(org["worker"], pos, supervisorId=str(org["boss"].pk), notifyRoute="supervisor")
    Member.objects.filter(pk=org["boss"].pk).update(status=Member.Status.DEACTIVATED)
    run_on(timezone.localdate())
    assert [m.to for m in notices()] == [["worker@example.com"]]


def test_supervisor_always_policy_copies_every_notice(org):
    res = as_("admin").put(
        "/api/workforce/settings",
        {
            "notifyEmployee": False,
            "notifySupervisor": "always",
            "adminDigest": False,
            "remindDaysBefore": [7, 1],
        },
        format="json",
    )
    assert res.status_code == 200, res.data
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=7)
    hire(org["worker"], pos, supervisorId=str(org["boss"].pk))
    run_on(timezone.localdate())
    assert [m.to for m in notices(exclude_digest=False)] == [["boss@example.com"]]


def test_digest_lists_each_overdue_course_once(org, lakewood):
    pos = new_position("Operator")
    other = new_position("Loader")
    require(pos, org["forklift"], dueWithinDays=1)
    require(other, org["forklift"], dueWithinDays=1)
    today = timezone.localdate()
    set_positions(org["worker"], [(pos, today - timedelta(days=9)), (other, today)])
    monday = today + timedelta(days=(7 - today.weekday()) % 7 or 7)
    run_on(monday)
    digest = [m for m in mail.outbox if m.subject.startswith("Overdue training this week")]
    assert len(digest) == 1
    assert digest[0].body.count("Forklift safety") == 1


# --- member status ------------------------------------------------------------------------


def test_invited_new_hire_with_a_future_start_is_unlocked_on_time(org, lakewood):
    """Was: the daily job only looked at active members, so someone who hadn't accepted
    their invite yet never had their future-start training unlocked or reminded."""
    newbie = make_member(lakewood, "newbie", status=Member.Status.INVITED)
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=7)
    start = timezone.localdate() + timedelta(days=3)
    hire(newbie, pos, starts_on=start, supervisorId=str(org["boss"].pk))
    run_on(start)
    assert Enrollment.objects.filter(member=newbie).exists()
    assert [m.to for m in notices()] == [["newbie@example.com"]]


def test_deactivated_employee_is_left_alone_until_reactivated(org):
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=7)
    start = timezone.localdate() + timedelta(days=2)
    hire(org["worker"], pos, starts_on=start, supervisorId=str(org["boss"].pk))
    Member.objects.filter(pk=org["worker"].pk).update(status=Member.Status.DEACTIVATED)
    run_on(start)
    assert not Enrollment.objects.filter(member=org["worker"]).exists()
    assert notices() == []
    Member.objects.filter(pk=org["worker"].pk).update(status=Member.Status.ACTIVE)
    run_on(start + timedelta(days=1))
    assert Enrollment.objects.filter(member=org["worker"]).exists()


# --- the daily job -------------------------------------------------------------------------


def test_one_employees_error_does_not_stop_the_rest_of_the_tenant(org, lakewood, monkeypatch):
    """Was: one failing employee aborted the whole tenant: nobody after them was
    unlocked and no reminders went out that day."""
    other = make_member(lakewood, "other")
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=7)
    start = timezone.localdate() + timedelta(days=1)
    hire(org["worker"], pos, starts_on=start)
    hire(other, pos, starts_on=start)
    real = services.sync_member

    def flaky(member, **kw):
        if member.pk == org["worker"].pk:
            raise RuntimeError("bad row")
        return real(member, **kw)

    monkeypatch.setattr(services, "sync_member", flaky)
    run_on(start)
    assert Enrollment.objects.filter(member=other).exists()
    assert [m.to for m in notices()] == [["other@example.com"]]


def test_job_skips_tenants_without_the_module(org, lakewood):
    pos = new_position()
    require(pos, org["forklift"], dueWithinDays=7)
    start = timezone.localdate() + timedelta(days=1)
    hire(org["worker"], pos, starts_on=start)
    lakewood.modules = [m for m in (lakewood.modules or []) if m != "training_matrix"]
    if lakewood.has_module("training_matrix"):
        pytest.skip("training_matrix can't be switched off in this tenant setup")
    lakewood.save()
    run_on(start)
    assert not Enrollment.objects.filter(member=org["worker"]).exists()


# --- retakes: knowledge checks and quiz attempts per cycle ---------------------------------


@pytest.fixture
def quiz_course(org):
    from tests.content import build_course

    return build_course(org["tenant"], org["admin"], max_attempts=1)


def _answer(client, lesson, question, option):
    res = client.post(
        f"/api/lessons/{lesson.pk}/check",
        {"questionId": question, "selectedOptionIds": [option]},
        format="json",
    )
    assert res.status_code == 200, res.data
    return res.data


def test_retake_knowledge_check_must_be_answered_again(org, quiz_course):
    """Was: knowledge-check answers from the first pass carried into the retake, so the
    first click (even a wrong one) completed the lesson again."""
    from apps.learning.models import LessonProgress

    pos = new_position()
    require(pos, quiz_course.course)
    hire(org["worker"], pos)
    worker = as_("worker")
    _answer(worker, quiz_course.checked, "q1", "a")
    done = _answer(worker, quiz_course.checked, "q2", "f")
    assert done["completion"] is not None
    finish(org["worker"], quiz_course.course, timezone.now())
    url = f"/api/workforce/employees/{org['worker'].pk}/retake/{quiz_course.course.pk}"
    assert as_("admin").post(url, {}, format="json").status_code == 200

    wrong = _answer(worker, quiz_course.checked, "q1", "b")
    assert wrong["firstTry"] is True and wrong["solved"] is False
    assert wrong["completion"] is None
    lp = LessonProgress.objects.get(lesson=quiz_course.checked)
    assert lp.completed_at is None


def test_quiz_attempt_limit_resets_each_cycle_and_replay_stays_in_its_cycle(org, quiz_course):
    from tests.content import FAILING, PASSING

    pos = new_position()
    require(pos, quiz_course.course)
    hire(org["worker"], pos)
    worker = as_("worker")
    url = f"/api/lessons/{quiz_course.exam.pk}/attempts"
    assert worker.post(url, {"responses": PASSING}, format="json").status_code == 200
    finish(org["worker"], quiz_course.course, timezone.now())
    as_("admin").post(
        f"/api/workforce/employees/{org['worker'].pk}/retake/{quiz_course.course.pk}",
        {},
        format="json",
    )
    failed = worker.post(url, {"responses": FAILING}, format="json")
    assert failed.status_code == 200 and failed.data["attemptsRemaining"] == 0
    assert worker.post(url, {"responses": PASSING}, format="json").status_code == 409


# --- the rules themselves --------------------------------------------------------------------


def test_route_rules_for_staff_without_email():
    # (route, employee has email) -> where notices go
    assert rules.route_of("employee", False) == "supervisor"
    assert rules.route_of("employee", True) == "employee"
    assert rules.route_of("auto", False) == "supervisor"
    assert rules.route_of("both", False) == "both"
    # A due reminder for PIN-only staff on the 'employee' route reaches the supervisor.
    assert rules.deliveries("due_7", "employee", False, True, "overdue", True) == (False, True)
    # ... and with no supervisor to reach, nobody can be emailed.
    assert rules.deliveries("due_7", "employee", False, True, "overdue", False) == (False, False)
