"""The client compliance and competency report and its PDF / PowerPoint exports."""

import datetime
import io
import zipfile
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import Role
from apps.audit.models import AuditEntry
from apps.learning.models import Enrollment, LessonProgress
from apps.practical.models import PracticalEvaluation
from apps.practical.skills import SKILL_IDS
from apps.reports import client_export
from conftest import client_for, make_member, sign_in
from tests.content import FAILING, PASSING, build_course

pytestmark = pytest.mark.django_db
URL = "/api/reports/client"


def as_(uid):
    return client_for(sign_in(uid))


def _skills(**results):
    return {s: {"result": results.get(f"s{s}", "pass"), "note": ""} for s in SKILL_IDS}


@pytest.fixture
def setup(lakewood):
    admin = make_member(lakewood, "admin", Role.TENANT_ADMIN)
    make_member(lakewood, "teacher", Role.INSTRUCTOR)
    content = build_course(lakewood, admin)
    now = timezone.now()
    people = {
        name: make_member(lakewood, name, display_name=name.title())
        for name in ("ada", "ben", "cy")
    }
    # Ada finished on time, Ben is two days overdue, Cy is due in ten days.
    Enrollment.objects.create(
        tenant=lakewood,
        course=content.course,
        member=people["ada"],
        due_at=now + timedelta(days=5),
        completed_at=now,
        progress_pct=100,
    )
    Enrollment.objects.create(
        tenant=lakewood,
        course=content.course,
        member=people["ben"],
        due_at=now - timedelta(days=2, hours=1),
        progress_pct=33,
    )
    Enrollment.objects.create(
        tenant=lakewood,
        course=content.course,
        member=people["cy"],
        due_at=now + timedelta(days=10),
    )
    exam = f"/api/lessons/{content.exam.pk}/attempts"
    assert as_("ada").post(exam, {"responses": PASSING}, format="json").status_code == 200
    assert as_("ben").post(exam, {"responses": FAILING}, format="json").status_code == 200
    assert as_("ben").post(exam, {"responses": PASSING}, format="json").status_code == 200
    ada = Enrollment.objects.get(member=people["ada"])
    LessonProgress.objects.update_or_create(
        tenant=lakewood, enrollment=ada, lesson=content.checked, defaults={"completed_at": now}
    )
    today = timezone.localdate()
    for name, evaluated, skills in (
        ("ada", today - timedelta(days=30), _skills()),
        ("ben", today - timedelta(days=3 * 365 + 10), _skills()),  # past re-evaluation
        ("cy", today, _skills(s05="needs_practice")),
    ):
        PracticalEvaluation.objects.create(
            tenant=lakewood,
            operator=people[name],
            evaluator=admin,
            truck_type="counterbalance_sit_down",
            training_date=evaluated,
            evaluation_date=evaluated,
            skills=skills,
            result="needs_practice" if name == "cy" else "pass",
            next_evaluation_due=evaluated.replace(year=evaluated.year + 3),
        )
    content.people = people
    return content


def test_only_tenant_admins_see_the_report(setup, acme):
    assert as_("ada").get(URL).status_code == 403
    assert as_("teacher").get(URL).status_code == 403
    assert as_("admin").get(URL).status_code == 200
    make_member(acme, "outsider", Role.TENANT_ADMIN)
    other = as_("outsider").get(URL).data
    assert other["tenant"]["id"] == "acme"
    assert other["summary"]["learners"] == 0 and other["compliance"]["practical"]["operators"] == 0
    assert as_("outsider").get(f"{URL}/export?kind=pdf").status_code == 200


def test_compliance_snapshot(setup):
    response = as_("admin").get(URL)
    assert response["Cache-Control"] == "no-store"
    data = response.data
    summary = data["summary"]
    assert (summary["learners"], summary["assigned"], summary["completed"]) == (3, 3, 1)
    assert (summary["overdue"], summary["dueSoon"], summary["completedOnTime"]) == (1, 1, 1)
    assert summary["complianceRate"] == 66.7 and summary["completionRate"] == 33.3
    assert summary["compliantLearners"] == 1

    (course,) = data["compliance"]["courses"]
    assert course["title"] == "AI Cyber Defender" and course["overdue"] == 1
    (overdue,) = data["compliance"]["overdue"]
    assert (overdue["memberName"], overdue["daysOverdue"]) == ("Ben", 2)

    statuses = {r["memberName"]: r["status"] for r in data["competency"]["learners"]}
    assert statuses == {"Ada": "compliant", "Ben": "non_compliant", "Cy": "at_risk"}
    assert [r["memberName"] for r in data["competency"]["learners"]] == ["Ben", "Cy", "Ada"]

    (regulation,) = data["compliance"]["regulations"]
    assert regulation["citation"] == "OWASP LLM01:2025"
    assert (regulation["learners"], regulation["covered"], regulation["coverageRate"]) == (
        3,
        1,
        33.3,
    )

    practical = data["compliance"]["practical"]
    assert (practical["current"], practical["expired"], practical["needsPractice"]) == (1, 1, 1)
    assert [r["status"] for r in practical["certifications"]] == [
        "expired",
        "needs_practice",
        "current",
    ]
    rack = next(s for s in practical["skills"] if s["skillId"] == "05")
    assert (rack["observed"], rack["passRate"]) == (3, 66.7)


def test_competency_and_trends(setup):
    data = as_("admin").get(URL).data
    (quiz,) = data["competency"]["quizzes"]
    assert quiz["quizTitle"] == "Knowledge check 5"
    assert (quiz["learners"], quiz["attempts"], quiz["passRate"]) == (2, 3, 100.0)
    assert quiz["firstAttemptPassRate"] == 50.0 and quiz["averageAttemptsToPass"] == 1.5
    assert data["summary"]["averageQuizScore"] == 100
    assert data["summary"]["firstAttemptPassRate"] == 50.0
    ben = next(r for r in data["competency"]["learners"] if r["memberName"] == "Ben")
    assert (ben["quizzesPassed"], ben["quizzesTaken"], ben["averageQuizScore"]) == (1, 1, 100)

    this_month = timezone.localdate().replace(day=1)
    assert len(data["trends"]) == 12
    latest = data["trends"][-1]
    assert latest["month"] == this_month.isoformat()
    assert (latest["completions"], latest["quizAttempts"]) == (1, 3)

    # A period before any of this activity has no attempts, but compliance is still now.
    old = as_("admin").get(f"{URL}?from=2024-01-01&to=2024-03-31").data
    assert old["competency"]["quizzes"] == [] and old["summary"]["overdue"] == 1
    assert [m["month"] for m in old["trends"]] == ["2024-01-01", "2024-02-01", "2024-03-01"]


def test_bad_parameters(setup):
    admin = as_("admin")
    assert admin.get(f"{URL}?from=yesterday").status_code == 400
    assert admin.get(f"{URL}?from=2026-02-01&to=2026-01-01").status_code == 400
    assert admin.get(f"{URL}?from=2020-01-01&to=2026-01-01").status_code == 400
    assert admin.get(f"{URL}?courseId=nope").status_code == 400
    assert admin.get(f"{URL}/export").status_code == 400
    assert admin.get(f"{URL}/export?kind=docx").status_code == 400


def test_exports_are_real_files_and_audited(setup, lakewood):
    lakewood.branding = {"colors": {"--assurance-color-primary": "#0A7C66"}}
    lakewood.save()
    admin = as_("admin")
    today = datetime.date.today().isoformat()

    pdf = admin.get(f"{URL}/export?kind=pdf")
    assert pdf.status_code == 200 and pdf["Content-Type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")
    assert f'filename="lakewood-compliance-competency-{today}.pdf"' in pdf["Content-Disposition"]

    deck = admin.get(f"{URL}/export?kind=pptx")
    assert deck.status_code == 200 and "presentationml" in deck["Content-Type"]
    with zipfile.ZipFile(io.BytesIO(deck.content)) as archive:
        names = archive.namelist()
        slides = [n for n in names if n.startswith("ppt/slides/slide")]
        assert len(slides) >= 8
        assert any(n.startswith("ppt/charts/") for n in names)
        text = b"".join(archive.read(n) for n in slides)
    assert b"Compliance &amp; Competency Report" in text and b"0A7C66" in text

    both = admin.get(f"{URL}/export?kind=both")
    assert both["Content-Type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(both.content)) as archive:
        assert sorted(n.rsplit(".", 1)[1] for n in archive.namelist()) == ["pdf", "pptx"]

    entries = AuditEntry.objects.filter(action="report.client.export").order_by("created_at")
    assert [e.details["format"] for e in entries] == ["pdf", "pptx", "both"]
    assert all(e.tenant_id == "lakewood" for e in entries)


def test_empty_tenant_still_exports(lakewood):
    lakewood.modules = ["courses"]
    lakewood.save()
    make_member(lakewood, "admin", Role.TENANT_ADMIN)
    data = as_("admin").get(URL).data
    assert data["compliance"]["practical"] is None
    assert data["summary"]["averageQuizScore"] is None
    for kind in ("pdf", "pptx"):
        assert as_("admin").get(f"{URL}/export?kind={kind}").status_code == 200


# --- tenant logo -----------------------------------------------------------------------


def _png(size=(1200, 400)) -> bytes:
    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", size, "#0A7C66").save(out, format="PNG")
    return out.getvalue()


def test_logo_fetch_refuses_unsafe_urls_without_connecting(monkeypatch):
    from apps.reports import logo

    def boom(*args):
        raise AssertionError("must not connect")

    monkeypatch.setattr(logo, "_download", boom)
    for url in (
        "http://logo.example.com/a.png",
        "https://logo.example.com:8443/a.png",
        "https://user:pw@logo.example.com/a.png",
        "",
    ):
        assert logo.fetch_png(url) is None
    monkeypatch.setattr(
        logo.socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("10.0.0.5", 443))]
    )
    assert logo.fetch_png("https://intranet.example.com/a.png") is None
    monkeypatch.setattr(
        logo.socket,
        "getaddrinfo",
        lambda *a, **k: [(2, 1, 6, "", ("93.184.216.34", 443)), (2, 1, 6, "", ("127.0.0.1", 443))],
    )
    assert logo.fetch_png("https://mixed.example.com/a.png") is None


def test_logo_is_reencoded_resized_and_cached(monkeypatch):
    from PIL import Image

    from apps.reports import logo

    calls = []
    monkeypatch.setattr(logo, "_public_address", lambda host: "93.184.216.34")

    def download(host, address, target):
        calls.append((host, address, target))
        return _png()

    monkeypatch.setattr(logo, "_download", download)
    png = logo.fetch_png("https://cdn.example.com/brand/logo.png?v=2")
    assert calls == [("cdn.example.com", "93.184.216.34", "/brand/logo.png?v=2")]
    assert Image.open(io.BytesIO(png)).size == (600, 200)
    assert logo.fetch_png("https://cdn.example.com/brand/logo.png?v=2") == png
    assert len(calls) == 1

    monkeypatch.setattr(logo, "_download", lambda *a: b"<svg onload=alert(1)>")
    assert logo.fetch_png("https://cdn.example.com/other.svg") is None


def test_exports_carry_the_logo(setup, monkeypatch, lakewood):
    from apps.reports import logo

    seen = []
    monkeypatch.setattr(logo, "fetch_png", lambda url: seen.append(url) or _png())
    lakewood.branding = {"logoUrl": "https://cdn.example.com/lakewood.png"}
    lakewood.save()
    admin = as_("admin")
    deck = admin.get(f"{URL}/export?kind=pptx")
    with zipfile.ZipFile(io.BytesIO(deck.content)) as archive:
        assert any(n.startswith("ppt/media/image") for n in archive.namelist())
    pdf = admin.get(f"{URL}/export?kind=pdf")
    assert pdf.status_code == 200 and b"/Subtype /Image" in pdf.content
    assert seen == ["https://cdn.example.com/lakewood.png"] * 2


# --- training matrix breakdown --------------------------------------------------------


def test_required_training_by_position_and_supervisor(lakewood):
    from apps.learning.models import Course
    from apps.workforce.models import TrainingAssignment

    make_member(lakewood, "admin", Role.TENANT_ADMIN)
    boss = make_member(lakewood, "boss", display_name="Bo Boss")
    workers = [make_member(lakewood, n, display_name=n.title()) for n in ("wes", "wyn")]
    forklift = Course.objects.create(tenant=lakewood, title="Forklift safety", status="published")
    loto = Course.objects.create(tenant=lakewood, title="Lockout/tagout", status="published")
    admin = as_("admin")
    position = admin.post("/api/workforce/positions", {"name": "Forklift Operator"}, format="json")
    pos = position.data["id"]
    for c in (forklift, loto):
        url = f"/api/workforce/positions/{pos}/requirements/{c.pk}"
        assert admin.put(url, {"dueWithinDays": 30}, format="json").status_code == 200
    for worker in workers:
        res = admin.put(
            f"/api/workforce/employees/{worker.pk}",
            {
                "positions": [{"positionId": pos, "startsOn": str(timezone.localdate())}],
                "supervisorId": str(boss.pk),
            },
            format="json",
        )
        assert res.status_code == 200, res.data
    # Wes is overdue on forklift and has finished lockout/tagout.
    wes = TrainingAssignment.objects.filter(member=workers[0])
    wes.filter(course=forklift).update(due_on=timezone.localdate() - timedelta(days=3))
    done = wes.get(course=loto).enrollment
    done.completed_at, done.progress_pct = timezone.now(), 100
    done.save()

    workforce = admin.get(URL).data["compliance"]["workforce"]
    (row,) = workforce["positions"]
    assert (row["name"], row["learners"], row["required"]) == ("Forklift Operator", 2, 4)
    assert (row["completed"], row["overdue"], row["complianceRate"]) == (1, 1, 75.0)
    (supervisor,) = workforce["supervisors"]
    assert (supervisor["name"], supervisor["reports"], supervisor["overdue"]) == ("Bo Boss", 2, 1)

    # Narrowed to one course, only that requirement counts.
    narrowed = admin.get(f"{URL}?courseId={loto.pk}").data["compliance"]["workforce"]
    assert narrowed["positions"][0]["required"] == 2
    assert narrowed["positions"][0]["overdue"] == 0

    deck = admin.get(f"{URL}/export?kind=pptx")
    with zipfile.ZipFile(io.BytesIO(deck.content)) as archive:
        text = b"".join(archive.read(n) for n in archive.namelist() if n.startswith("ppt/slides/"))
    assert b"Required training by position" in text and b"Bo Boss" in text

    lakewood.modules = [m for m in lakewood.modules if m != "training_matrix"]
    lakewood.save()
    assert admin.get(URL).data["compliance"]["workforce"] is None


@pytest.mark.skipif(client_export.forge_report is None, reason="forge_report wheel not installed")
def test_exports_are_rendered_in_rust(setup):
    pdf = as_("admin").get(f"{URL}/export?kind=pdf").content
    assert b"forge-report" in pdf  # the PDF producer
    deck = as_("admin").get(f"{URL}/export?kind=pptx").content
    with zipfile.ZipFile(io.BytesIO(deck)) as archive:
        assert archive.read("docProps/app.xml").find(b"Soteria Forge") > 0
        books = [n for n in archive.namelist() if n.startswith("ppt/embeddings/")]
        assert books and all(n.endswith(".xlsx") for n in books)
        with zipfile.ZipFile(io.BytesIO(archive.read(books[0]))) as book:
            assert "xl/worksheets/sheet1.xml" in book.namelist()


def test_python_renderers_still_work(setup, monkeypatch):
    monkeypatch.setattr(client_export, "forge_report", None)
    pdf = as_("admin").get(f"{URL}/export?kind=pdf").content
    assert pdf.startswith(b"%PDF") and b"forge-report" not in pdf
    deck = as_("admin").get(f"{URL}/export?kind=pptx").content
    with zipfile.ZipFile(io.BytesIO(deck)) as archive:
        assert any(n.startswith("ppt/charts/") for n in archive.namelist())


@pytest.mark.skipif(client_export.forge_report is None, reason="forge_report wheel not installed")
def test_a_rust_failure_falls_back_to_python(setup, monkeypatch):
    def broken(*_):
        raise client_export.forge_report.RenderError("boom")

    monkeypatch.setattr(client_export.forge_report, "report_pdf", broken)
    pdf = as_("admin").get(f"{URL}/export?kind=pdf").content
    assert pdf.startswith(b"%PDF") and b"forge-report" not in pdf
