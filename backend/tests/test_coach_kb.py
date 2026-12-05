"""`manage.py load_coach_kb`: Markdown folders become approved tutor sources."""

import io

import pytest
from django.core.management import CommandError, call_command

from apps.accounts.models import Role
from apps.audit.models import AuditEntry
from apps.coach.management.commands.load_coach_kb import DEFAULT_DIR
from apps.coach.models import Source
from apps.coach.provider import Ollama
from apps.learning.models import Course
from apps.tenants import rls
from conftest import make_member

pytestmark = pytest.mark.django_db


@pytest.fixture
def setup(lakewood, monkeypatch, tmp_path):
    make_member(lakewood, "teacher", Role.INSTRUCTOR)
    with rls.bypass():
        course = Course.objects.create(tenant=lakewood, title="Forklift", status="published")
    embedded = []

    def embed(self, texts, **kwargs):
        embedded.extend(texts)
        return [[1.0] + [0.0] * 1023 for _ in texts]

    monkeypatch.setattr(Ollama, "verify_models", lambda self: None)
    monkeypatch.setattr(Ollama, "embed", embed)
    (tmp_path / "a.md").write_text(
        "---\nlabel: OSHA rule\nreference: https://www.osha.gov/x\nedition: 2026\n---\n\n"
        "Sound the horn at cross aisles."
    )
    (tmp_path / "b.md").write_text("No front matter here.")
    return course, tmp_path, embedded


def load(tmp_path, *extra):
    out = io.StringIO()
    call_command(
        "load_coach_kb",
        "--tenant",
        "lakewood",
        "--course",
        "Forklift",
        "--dir",
        str(tmp_path),
        *extra,
        stdout=out,
    )
    return out.getvalue()


def test_loads_cites_and_skips_unchanged(setup):
    course, folder, embedded = setup
    assert "would load" in load(folder, "--dry-run") and not embedded
    load(folder)
    with rls.bypass():
        sources = {s.title: s for s in Source.objects.filter(course=course)}
        assert set(sources) == {"OSHA rule", "b"}
        assert sources["OSHA rule"].reference_url == "https://www.osha.gov/x"
        assert sources["OSHA rule"].chunks.get().text == "Sound the horn at cross aisles."
        assert AuditEntry.objects.filter(action="coach.source.approved").count() == 2
    assert len(embedded) == 2
    assert load(folder).count("unchanged") == 2 and len(embedded) == 2
    (folder / "b.md").write_text("Changed text.")
    load(folder)
    with rls.bypass():
        assert Source.objects.filter(course=course).count() == 2
        assert Source.objects.get(title="b").chunks.get().text == "Changed text."


def test_needs_a_course_and_an_approver(setup, lakewood):
    _, folder, _ = setup
    with pytest.raises(CommandError):
        call_command("load_coach_kb", "--tenant", "lakewood", "--course", "Nope", "--dir", folder)
    with pytest.raises(CommandError):
        load(folder, "--approved-by", "nobody@example.com")


def test_forklift_kb_fits_the_ingestion_limits():
    from apps.coach.documents import split_pages
    from apps.coach.management.commands.load_coach_kb import read_source

    files = sorted(DEFAULT_DIR.glob("*.md"))
    assert len(files) >= 5
    for path in files:
        meta, body = read_source(path)
        assert meta["label"] and meta["reference"].startswith("https://")
        assert len(body) <= 60000
        split_pages([(None, body)])  # raises past 80 chunks
