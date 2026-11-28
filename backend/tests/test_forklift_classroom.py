"""The Forklift classroom slide decks (SCORM 1.2) and `seed_forklift_classroom`."""

import io
import re
import zipfile
from pathlib import Path

import pytest
from defusedxml.ElementTree import fromstring
from django.core.management import CommandError, call_command

from apps.accounts.models import Role
from apps.assessments.grading import grade, parse_questions
from apps.assessments.models import Quiz
from apps.audit.models import AuditEntry
from apps.learning.models import Course, Enrollment, Lesson, Module
from apps.standards import storage
from apps.standards.models import Binding, Package
from apps.standards.packages import inspect_zip
from apps.standards.slides import TEXT_PAIRS, build_deck
from apps.standards.slides.forklift import (
    CLASSROOM,
    COURSE_TITLE,
    DATA_DIR,
    QUIZ_TITLE,
    citations,
    deck_specs,
    jpeg_size,
    read_image,
)
from apps.tenants import rls
from conftest import client_for, make_member, sign_in

FIXTURES = Path(__file__).parent / "fixtures" / "forklift_classroom"
IMAGES = FIXTURES / "images"


def decks(source=FIXTURES, images=IMAGES):
    specs = deck_specs(source)
    names = {n for s in specs for figs in s["images"].values() for n, _ in figs}
    pictures = {n: read_image(images, n) for n in names}
    return [(spec, build_deck(spec, pictures)) for spec in specs]


@pytest.fixture(scope="module")
def built():
    return decks()


def files(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


# --- deck generator ------------------------------------------------------------------


def test_all_ten_warehouse_modules_get_a_deck(built):
    assert [spec["n"] for spec, _ in built] == list(range(1, 11))
    assert built[-1][0]["next"] == "The knowledge quiz"


def test_each_deck_is_a_valid_single_sco_scorm_12_package(built):
    for spec, raw in built:
        metadata, _ = inspect_zip(raw)  # the import worker's own validation
        assert metadata["version"] == "1.2"
        assert metadata["launch"] == "index.html"
        assert metadata["title"] == f"Module {spec['n']:02d} · {spec['name']}"
        body = files(raw)
        assert "index.html" in body
        manifest = fromstring(body["imsmanifest.xml"])
        listed = {n.get("href") for n in manifest.iter() if n.tag.endswith("}file")}
        assert listed == set(body) - {"imsmanifest.xml"}
        assert len(raw) < 2_000_000


def test_decks_are_deterministic():
    assert [raw for _, raw in decks()] == [raw for _, raw in decks()]


def test_deck_reports_completion_through_the_scorm_12_api(built):
    html = files(built[0][1])["index.html"].decode()
    assert "win.API" in html and "window.opener" in html  # API discovery
    assert 'LMSInitialize("")' in html
    assert 'set("cmi.core.lesson_status", "completed")' in html
    assert "if (index === total - 1) complete();" in html
    assert 'LMSCommit("")' in html and 'LMSFinish("")' in html
    assert "cmi.core.lesson_location" in html  # resume


def test_slides_follow_the_module_outline(built):
    spec, raw = built[0]
    html = files(raw)["index.html"].decode()
    titles = re.findall(r'data-title="([^"]+)"', html)
    assert titles == [
        "Title",
        "Objective",
        "Rule 1 of 4",
        "Rule 2 of 4",
        "Rule 3 of 4",
        "Rule 4 of 4",
        "Know the hazard",
        "Discuss",
        "On your truck",
        "End of module",
    ]
    assert "Module 01 · Floor Staging" in html
    assert "29 CFR 1910.178(m)(1), (m)(2), (n)(6)" in html  # cite kept exactly
    assert "Done on site with your trainer" in html
    for question in CLASSROOM[1]["discuss"]:
        assert question.replace("'", "&#x27;") in html
    assert 'aria-live="polite"' in html
    assert "prefers-reduced-motion" in html and ":focus-visible" in html
    assert "ArrowRight" in html and 'id="next"' in html and 'id="counter"' in html


def test_images_carry_their_captions_as_alt_text(built):
    for spec, raw in built:
        body = files(raw)
        html = body["index.html"].decode()
        images = re.findall(r'<img src="assets/img/([^"]+)" alt="([^"]*)"', html)
        expected = [(f"{n}.jpg", c) for figs in spec["images"].values() for n, c in figs]
        assert sorted(images) == sorted((n, c.replace("'", "&#x27;")) for n, c in expected)
        assert all(alt for _, alt in images)
        assert all(f"assets/img/{name}" in body for name, _ in images)
        assert all(
            re.search(r'<img [^>]*alt="[^"]+"', tag) for tag in re.findall(r"<img [^>]*>", html)
        )
    # Teach points are matched to their pictures, not just dealt out in order.
    first = built[0][0]["images"]
    assert [n for n, _ in first[0]] == ["ang_side_low"]
    assert [n for n, _ in first[3]] == ["ang_side_raised"]


def test_the_classroom_text_does_not_send_learners_to_the_simulator(built):
    for spec, raw in built:
        html = files(raw)["index.html"].decode().lower()
        assert "simulator" not in html, spec["n"]
        assert "ends the shift" not in html
        assert "strikes" not in html


def test_brand_colors_meet_wcag_contrast():
    def luminance(hex_color):
        channels = [int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    for fg, bg, size in TEXT_PAIRS:
        light, dark = sorted([luminance(fg), luminance(bg)], reverse=True)
        ratio = (light + 0.05) / (dark + 0.05)
        assert ratio >= (4.5 if size == "normal" else 3.0), (fg, bg, round(ratio, 2))


def test_osha_citations_are_split_without_rewording():
    assert citations("29 CFR 1910.178(m)(1), (m)(2), (n)(6)") == [
        "29 CFR 1910.178(m)(1)",
        "29 CFR 1910.178(m)(2)",
        "29 CFR 1910.178(n)(6)",
    ]
    assert citations("29 CFR 1910.178(l)(2)(ii), (l)(6)") == [
        "29 CFR 1910.178(l)(2)(ii)",
        "29 CFR 1910.178(l)(6)",
    ]


def test_repo_images_are_optimized_jpegs():
    for path in sorted((DATA_DIR / "images").glob("*")):
        raw = path.read_bytes()
        assert path.suffix == ".jpg"
        assert jpeg_size(raw)[0] <= 1600, path.name
        assert len(raw) < 400_000, path.name


# --- seed command --------------------------------------------------------------------


@pytest.fixture
def stored(lakewood, settings, tmp_path):
    settings.DEBUG = True
    settings.STANDARDS_ENABLED = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path)
    return make_member(lakewood, "admin", Role.TENANT_ADMIN)


def seed(tenant, *args):
    call_command(
        "seed_forklift_classroom",
        "--tenant",
        tenant.pk,
        "--source",
        str(FIXTURES),
        "--images",
        str(IMAGES),
        *args,
    )


@pytest.mark.django_db
def test_seed_creates_course_modules_slide_lessons_and_quiz(lakewood, stored, tmp_path):
    seed(lakewood, "--no-process")
    course = Course.objects.get(tenant=lakewood, title=COURSE_TITLE)
    assert course.status == "draft"
    assert "does not by itself certify an operator" in course.description
    assert "29 CFR 1910.178(l)" in course.description
    assert "on site" in course.description
    modules = list(course.modules.order_by("order"))
    assert [m.title for m in modules][:2] == [
        "Module 01 · Floor Staging",
        "Module 02 · High-Rack Putaway",
    ]
    assert modules[9].title == "Module 10 · Warehouse Review"
    assert modules[10].title == "Knowledge quiz"
    assert len(modules) == 11

    slides = Lesson.objects.filter(module__course=course, content_type="scorm")
    assert slides.count() == 10
    first = slides.get(module=modules[0])
    assert first.scorm_version == "1.2"
    assert first.quiz is None
    assert first.framework_tags == [
        "29 CFR 1910.178(m)(1)",
        "29 CFR 1910.178(m)(2)",
        "29 CFR 1910.178(n)(6)",
    ]
    assert [p["body"] for p in first.key_points][0].startswith("Carry the load low")
    assert len(first.key_points) == 4

    # Stored exactly where an upload puts it, pending for the worker.
    package = Binding.objects.get(lesson=first).package
    assert package.status == "pending"
    assert package.created_by == stored
    raw = storage.get(storage.key_for(lakewood.pk, package.pk, "upload.zip"), limit=50_000_000)
    assert inspect_zip(raw)[0]["sha256"] == package.sha256
    assert AuditEntry.objects.filter(action="standards.package.uploaded").count() == 10

    quiz_lesson = Lesson.objects.get(module=modules[10])
    assert quiz_lesson.content_type == "quiz"
    quiz = quiz_lesson.quiz
    assert quiz.title == QUIZ_TITLE
    # The yard and rail questions (skill 08) are not taught here, so they are left out.
    assert len(quiz.questions) == 25
    assert quiz.pass_threshold == 80  # 20 of 25
    prompts_lower = " ".join(q["prompt"].lower() for q in quiz.questions)
    assert "railroad" not in prompts_lower and "yard" not in prompts_lower
    assert "25 questions, pass mark 20/25" in course.description
    assert quiz.questions[0]["feedback"]["correct"].endswith("[29 CFR 1910.178(q)(7)]")
    prompts = [q["prompt"] for q in quiz.questions]
    assert not any("simulator" in p.lower() for p in prompts)
    questions = parse_questions(quiz.questions)
    answers = [
        {
            "questionId": q["id"],
            "selectedOptionIds": [o["id"] for o in q["options"] if o.get("isCorrect")],
        }
        for q in questions
    ]
    assert grade(questions, answers, quiz.pass_threshold).score_pct == 100
    # 20 of 25 passes, 19 does not.
    for right, passed in ((20, True), (19, False)):
        mixed = answers[:right] + [
            {"questionId": a["questionId"], "selectedOptionIds": ["zzz"]} for a in answers[right:]
        ]
        assert grade(questions, mixed, quiz.pass_threshold).passed is passed


@pytest.mark.django_db
def test_seed_processes_packages_with_the_worker_so_lessons_are_ready(lakewood, stored, settings):
    seed(lakewood, "--publish")
    assert Course.objects.get(tenant=lakewood).status == "published"
    packages = Package.objects.filter(tenant=lakewood)
    assert packages.count() == 10
    assert set(packages.values_list("status", flat=True)) == {"ready"}, list(
        packages.values_list("error", flat=True)
    )
    package = Binding.objects.get(lesson__module__title="Module 01 · Floor Staging").package
    assert package.launch_path == "index.html"
    assert package.scorm_version == "1.2"
    assert "assets/img/ang_side_low.jpg" in package.files

    # A learner launches the slide lesson, and the deck's "completed" completes it.
    settings.STANDARDS_CONTENT_ORIGIN = "https://content.example.test"
    settings.STANDARDS_APP_ORIGINS = ["https://learner.example.test"]
    learner = make_member(lakewood, "learner")
    course = Course.objects.get(tenant=lakewood)
    Enrollment.objects.create(tenant=lakewood, course=course, member=learner)
    lesson = Lesson.objects.get(module__title="Module 01 · Floor Staging")
    client = client_for(sign_in("learner"))
    launch = client.post(
        f"/api/standards/lessons/{lesson.pk}/launch", HTTP_ORIGIN="https://learner.example.test"
    )
    assert launch.status_code == 201, launch.data
    done = client.post(
        f"/api/standards/launches/{launch.data['id']}/commit",
        {"sequence": 1, "cmi": {"cmi": {"core": {"lesson_status": "completed"}}}},
        format="json",
    )
    assert done.status_code == 200, done.data
    assert done.data["completion"] is not None


@pytest.mark.django_db
def test_seed_is_idempotent(lakewood, stored):
    seed(lakewood, "--no-process", "--publish")
    lessons = set(Lesson.objects.values_list("id", flat=True))
    packages = set(Package.objects.values_list("id", flat=True))
    Module.objects.update(label="stale")
    seed(lakewood, "--no-process")
    assert Course.objects.count() == 1
    assert Module.objects.count() == 11
    assert Quiz.objects.count() == 1
    assert set(Lesson.objects.values_list("id", flat=True)) == lessons
    assert set(Package.objects.values_list("id", flat=True)) == packages  # unchanged decks
    assert Binding.objects.count() == 10
    assert not Module.objects.filter(label="stale").exists()
    assert Course.objects.get().status == "published"


@pytest.mark.django_db
def test_a_changed_deck_gets_a_new_package_and_the_old_one_is_archived(lakewood, stored, tmp_path):
    seed(lakewood, "--no-process")
    source = tmp_path / "source"
    source.mkdir()
    (source / "forge-course.json").write_bytes((FIXTURES / "forge-course.json").read_bytes())
    course = (FIXTURES / "course.json").read_text()
    (source / "course.json").write_text(
        course.replace("Travel with the forks low", "Travel with the forks LOW")
    )
    call_command(
        "seed_forklift_classroom",
        "--tenant",
        lakewood.pk,
        "--source",
        str(source),
        "--images",
        str(IMAGES),
        "--no-process",
    )
    binding = Binding.objects.get(lesson__module__title="Module 01 · Floor Staging")
    assert binding.package.status == "pending"
    assert Package.objects.filter(status="archived").count() == 1
    assert Package.objects.count() == 11


@pytest.mark.django_db
def test_seed_runs_under_rls_without_a_bypass_from_the_caller(lakewood, acme, stored):
    make_member(acme, "acme-admin", Role.TENANT_ADMIN)
    rls.set_bypass(False)
    try:
        seed(lakewood, "--no-process")
        seed(acme, "--no-process")
    finally:
        rls.set_bypass(True)
    assert Course.objects.filter(tenant=lakewood, title=COURSE_TITLE).count() == 1
    assert Course.objects.filter(tenant=acme, title=COURSE_TITLE).count() == 1
    for model in (Lesson, Package, Binding, Quiz):
        assert model.objects.filter(tenant=lakewood).exists()
        assert model.objects.filter(tenant=acme).exists()
    assert not Binding.objects.filter(tenant=acme, lesson__tenant=lakewood).exists()
    assert not Binding.objects.filter(tenant=acme, package__tenant=lakewood).exists()


@pytest.mark.django_db
def test_seed_needs_a_staff_author_and_a_known_tenant(lakewood, settings, tmp_path):
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path)
    make_member(lakewood, "learner")
    with pytest.raises(CommandError, match="no active admin or instructor"):
        seed(lakewood, "--no-process")
    with pytest.raises(CommandError, match="No active member"):
        seed(lakewood, "--no-process", "--author", "nobody@example.com")
    assert not Course.objects.exists()
    with pytest.raises(CommandError, match="No tenant"):
        call_command(
            "seed_forklift_classroom",
            "--tenant",
            "nope",
            "--source",
            str(FIXTURES),
            "--images",
            str(IMAGES),
        )


@pytest.mark.django_db
def test_seed_reports_missing_sources(lakewood, stored, tmp_path):
    with pytest.raises(CommandError, match="unusable"):
        call_command("seed_forklift_classroom", "--tenant", lakewood.pk, "--source", str(tmp_path))
    with pytest.raises(CommandError, match="unusable"):
        call_command(
            "seed_forklift_classroom",
            "--tenant",
            lakewood.pk,
            "--source",
            str(FIXTURES),
            "--images",
            str(tmp_path),
        )
