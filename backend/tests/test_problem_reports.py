"""Report a problem: a ticket that knows the page, course, lesson and slide it came from,
emails the support desk at once, and links straight back to the spot."""

import pytest
from django.core import mail

from apps.accounts.models import Role
from apps.audit.models import AuditEntry
from apps.learning.models import Course, Lesson, Module
from apps.support.models import Ticket
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db(transaction=False)


@pytest.fixture
def setup(lakewood, acme, settings):
    settings.SUPPORT_NOTIFY_EMAILS = ["desk@example.com"]
    settings.SUPPORT_NOTIFY_TENANT_ADMINS = False
    course = Course.objects.create(
        tenant=lakewood, title="Forklift Basics", status="published", content_version="1.2.0"
    )
    module = Module.objects.create(tenant=lakewood, course=course, title="Module 1")
    lesson = Lesson.objects.create(
        tenant=lakewood, module=module, title="Pre-use inspection", content_type="slides"
    )
    other_course = Course.objects.create(tenant=acme, title="Acme secret", status="published")
    return {
        "ana": make_member(lakewood, "ana"),
        "boss": make_member(lakewood, "boss", Role.TENANT_ADMIN),
        "root": make_member(None, "root", Role.SUPERADMIN),
        "course": course,
        "lesson": lesson,
        "other_course": other_course,
    }


def as_(uid, tenant=None):
    return client_for(sign_in(uid), tenant)


def report(uid="ana", **body):
    res = as_(uid).post("/api/support/problems", body, format="json")
    assert res.status_code == 201, res.content
    return res.data


def lesson_context(setup, **extra):
    return {
        "app": "learner",
        "path": f"/courses/{setup['course'].pk}/lessons/{setup['lesson'].pk}",
        "lessonId": str(setup["lesson"].pk),
        "slide": 7,
        "slideCount": 12,
        "screen": "390x844",
        "lang": "es",
        "online": True,
        **extra,
    }


def test_report_files_a_problem_ticket_with_the_spot(setup, lakewood):
    data = report(reason="wrong_answer", note="B is right, not C", context=lesson_context(setup))
    assert data["number"].startswith(f"{lakewood.identity_number}-")
    assert data["category"] == "problem"
    ticket = Ticket.objects.get(number=data["number"])
    assert ticket.reason == "wrong_answer"
    # Course and version come from the server, looked up from the lesson.
    assert ticket.context["courseId"] == str(setup["course"].pk)
    assert ticket.context["courseTitle"] == "Forklift Basics"
    assert ticket.context["lessonTitle"] == "Pre-use inspection"
    assert ticket.context["contentVersion"] == "1.2.0"
    assert ticket.subject == (
        "Problem: The answer is wrong · Forklift Basics · Pre-use inspection · slide 7 of 12"
    )
    assert [m.body for m in ticket.messages.all()] == ["B is right, not C"]
    assert AuditEntry.objects.filter(action="support.problem.reported").count() == 1


def test_desk_is_emailed_at_once_with_where_and_a_link_to_the_slide(
    setup, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        data = report(reason="media", blocking=True, context=lesson_context(setup))
    assert len(mail.outbox) == 1
    msg = mail.outbox[0]
    assert msg.to == ["desk@example.com"]
    assert data["number"] in msg.subject and "slide 7" in msg.subject
    assert "Video or sound won't play" in msg.body
    assert "It stops their work" in msg.body
    assert "content version 1.2.0" in msg.body
    assert f"/lessons/{setup['lesson'].pk}?slide=7" in msg.body
    assert f"/support/{data['number']}" in msg.body


def test_note_is_optional(setup):
    data = report(reason="broken", context={"path": "/progress", "pageTitle": "My progress"})
    ticket = Ticket.objects.get(number=data["number"])
    assert ticket.subject == "Problem: The page looks broken · My progress"
    assert ticket.messages.get().body == "The page looks broken"


def test_another_tenants_course_is_not_trusted(setup):
    data = report(
        reason="other",
        context={"courseId": str(setup["other_course"].pk), "path": "/courses/x"},
    )
    ticket = Ticket.objects.get(number=data["number"])
    assert "courseId" not in ticket.context and "courseTitle" not in ticket.context
    assert "Acme" not in ticket.subject


def test_context_is_cleaned(setup):
    data = report(
        reason="words",
        context={
            "path": "/reset-password?token=secret#x",
            "evil": "<script>",
            "slide": "7",  # not an int: dropped
            "pageTitle": "  Lots   of   space  " + "x" * 400,
            "app": "hacker",
        },
    )
    ctx = Ticket.objects.get(number=data["number"]).context
    assert ctx["path"] == "/reset-password"  # the query (and its token) never kept
    assert "evil" not in ctx and "slide" not in ctx
    assert ctx["app"] == "learner"
    assert ctx["pageTitle"].startswith("Lots of space x") and len(ctx["pageTitle"]) == 200


def test_staff_see_details_and_spot_link_learner_does_not(setup):
    data = report(reason="stuck", context=lesson_context(setup))
    mine = as_("ana").get(f"/api/support/tickets/{data['number']}").data["ticket"]
    assert mine["report"]["reasonLabel"] == "Stuck: can't go on"
    assert "spotUrl" not in mine["report"] and "context" not in mine["report"]

    for staff in ("boss", "root"):
        seen = as_(staff).get(f"/api/support/tickets/{data['number']}").data["ticket"]
        assert seen["report"]["spotUrl"].endswith(
            f"/courses/{setup['course'].pk}/lessons/{setup['lesson'].pk}?slide=7"
        )
        assert any("content version 1.2.0" in line for line in seen["report"]["details"])
    inbox = as_("root").get("/api/support/inbox").data["tickets"]
    assert inbox[0]["category"] == "problem"


def test_ios_report_links_to_the_same_lesson_on_the_web(setup):
    ctx = {"app": "ios", "lessonId": str(setup["lesson"].pk), "appVersion": "2.3 (41)"}
    data = report(reason="other", context=ctx)
    seen = as_("boss").get(f"/api/support/tickets/{data['number']}").data["ticket"]
    assert seen["report"]["spotUrl"].endswith(f"/lessons/{setup['lesson'].pk}")
    assert any("app ios 2.3 (41)" in line for line in seen["report"]["details"])


def test_android_report_also_links_to_the_lesson_on_the_web(setup):
    ctx = {"app": "android", "lessonId": str(setup["lesson"].pk), "appVersion": "0.5.0 (5)"}
    data = report(reason="other", context=ctx)
    seen = as_("boss").get(f"/api/support/tickets/{data['number']}").data["ticket"]
    assert seen["report"]["spotUrl"].endswith(f"/lessons/{setup['lesson'].pk}")
    assert any("app android 0.5.0 (5)" in line for line in seen["report"]["details"])


def test_admin_app_report_links_to_the_admin_site(setup, settings):
    data = report("boss", reason="broken", context={"app": "admin", "path": "/members"})
    seen = as_("root").get(f"/api/support/tickets/{data['number']}").data["ticket"]
    assert seen["report"]["spotUrl"] == f"https://lakewood.{settings.ADMIN_ROOT_DOMAIN}/members"


def test_bad_reason_is_refused_and_options_list_reasons(setup):
    res = as_("ana").post("/api/support/problems", {"reason": "nope"}, format="json")
    assert res.status_code == 400
    options = as_("ana").get("/api/support/options").data
    assert [r["value"] for r in options["reasons"]][:2] == ["wrong_answer", "words"]
    # Only the button files "Problem on a page"; the new-ticket form doesn't offer it.
    assert "problem" not in [c["value"] for c in options["categories"]]


def test_superadmin_without_a_tenant_cannot_file(setup):
    res = as_("root").post("/api/support/problems", {"reason": "other"}, format="json")
    assert res.status_code == 403


def test_sim_report_names_the_learners_latest_run(setup, lakewood):
    from datetime import timedelta

    from django.utils import timezone

    from apps.learning.models import Enrollment
    from apps.standards.models import AuSession

    sim = Lesson.objects.create(
        tenant=lakewood,
        module=setup["lesson"].module,
        title="Drive the route",
        content_type="unity",
    )
    enrollment = Enrollment.objects.create(
        tenant=lakewood, course=setup["course"], member=setup["ana"]
    )
    run = AuSession.objects.create(
        tenant=lakewood,
        enrollment=enrollment,
        lesson=sim,
        au_url="https://example.com/sim/index.html",
        fetch_hash="x" * 64,
        expires_at=timezone.now() + timedelta(hours=1),
    )
    data = report(reason="stuck", context={"lessonId": str(sim.pk), "path": "/x"})
    ctx = Ticket.objects.get(number=data["number"]).context
    assert ctx["simSession"] == str(run.pk)
    assert ctx["lessonType"] == "unity"
