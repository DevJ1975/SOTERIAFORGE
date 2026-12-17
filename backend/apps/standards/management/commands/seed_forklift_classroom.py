"""Load the instructor-led course "Forklift Operator: Classroom (Warehouse)" for a tenant.

    python manage.py seed_forklift_classroom --tenant <id> [--publish]
        [--source <ForkliftSim>/Classroom] [--images <ForkliftSim>/Screenshots]
        [--author <staff email>] [--no-process]

Modules 01-10 each get one SCORM 1.2 lesson: a Forge-branded slide deck built by
`apps.standards.slides` from the simulator's course text (reworded for a live class, see
`slides/forklift.py`). A final module holds the knowledge quiz: the simulator's 30
questions without the five yard and rail ones (skill 08, not taught here), so 25
questions, pass 80% = 20/25.
`--source`/`--images` default to the repo copy in backend/data/forklift_classroom.

Packages go in exactly as an upload does (`PackagesView.post`): a pending `Package`, its
ZIP stored by `storage.put` at `standards/<tenant>/<package>/upload.zip`, an audit entry.
Each lesson is bound to its package (`Binding`, as `AttachView` does). Then, unless
`--no-process`, the command runs the `process_scorm` worker until they are processed; with
`--no-process` the scheduled worker picks them up. A lesson launches once its package is
ready and the course is published.

Idempotent: matched by tenant + title (modules by course + title, lessons by module +
title). The ZIPs are deterministic, so an unchanged deck keeps its package; a changed one
gets a new package and the old one is archived.
"""

import hashlib
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import Member, Role
from apps.assessments.grading import MalformedQuiz, parse_questions
from apps.assessments.models import Quiz
from apps.audit.models import record
from apps.learning import versioning
from apps.learning.models import Course, Lesson, Module, PublishStatus
from apps.standards import storage
from apps.standards.models import Binding, Launch, Package
from apps.standards.packages import MAX_ZIP, InvalidPackage, inspect_zip
from apps.standards.slides import build_deck
from apps.standards.slides.forklift import (
    COURSE_TITLE,
    DATA_DIR,
    QUIZ_TITLE,
    SourceError,
    citations,
    course_description,
    deck_specs,
    load_quiz,
    read_image,
)
from apps.tenants import rls
from apps.tenants.models import Tenant

from .seed_forklift_demo import refile

LESSON_TITLE = "Classroom slides"
QUIZ_MODULE = "Knowledge quiz"
OPTION_IDS = "abcdefgh"
LIVE = {Package.Status.PENDING, Package.Status.PROCESSING, Package.Status.READY}


def quiz_questions(quiz: dict) -> list[dict]:
    """The simulator's quiz in the platform's question format, keys and reasons kept."""
    questions = []
    for i, q in enumerate(quiz["questions"], start=1):
        options = [
            {"id": OPTION_IDS[k], "text": text, **({"isCorrect": True} if k == q["a"] else {})}
            for k, text in enumerate(q["o"])
        ]
        source = (q.get("osha") or "").strip()
        if source.startswith("("):
            why = f"{q['why']} [29 CFR 1910.178{source}]"
        elif source and source != "-":
            why = f"{q['why']} [{source}]"  # e.g. "Operator manual"
        else:
            why = q["why"]
        questions.append(
            {
                "id": f"q{i:02d}",
                "type": "mcq",
                "prompt": q["q"],
                "points": 1,
                "options": options,
                "answerKey": [],
                "feedback": {"correct": why, "incorrect": why},
            }
        )
    return questions


class Command(BaseCommand):
    help = "Load (or refresh) 'Forklift Operator: Classroom (Warehouse)' for a tenant."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", required=True, help="Tenant id (slug)")
        parser.add_argument(
            "--source", default=str(DATA_DIR), help="Folder with course.json and forge-course.json"
        )
        parser.add_argument(
            "--images", default=str(DATA_DIR / "images"), help="Folder with the module images"
        )
        parser.add_argument("--author", help="Email of the staff member the packages are from")
        parser.add_argument("--publish", action="store_true", help="Publish the course")
        parser.add_argument(
            "--no-process",
            action="store_true",
            help="Leave the packages pending for the scheduled process_scorm worker",
        )

    def handle(self, *args, tenant, source, images, author, publish, no_process, **options):
        source, images = Path(source), Path(images)
        try:
            specs = deck_specs(source)
            quiz_source = load_quiz(source)
            pictures = {
                name: read_image(images, name)
                for spec in specs
                for figures in spec["images"].values()
                for name, _caption in figures
            }
        except (SourceError, KeyError, IndexError) as err:
            raise CommandError(f"The classroom sources are unusable: {err}") from err
        try:
            questions = parse_questions(quiz_questions(quiz_source))
        except (MalformedQuiz, KeyError, IndexError) as err:
            raise CommandError(f"The quiz is malformed: {err}") from err
        total = len(questions)
        pass_pct, passing = quiz_source["passPct"], quiz_source["passCount"]

        decks = []
        for spec in specs:
            raw = build_deck(spec, pictures)
            if len(raw) > MAX_ZIP:
                raise CommandError(f"Module {spec['n']} deck exceeds the 50 MB upload limit.")
            try:
                inspect_zip(raw)  # the worker's own check, so a bad deck fails here, not later
            except InvalidPackage as err:
                raise CommandError(f"Module {spec['n']} deck is not importable: {err}") from err
            decks.append((spec, raw))

        if not settings.STANDARDS_ENABLED:
            self.stderr.write("STANDARDS_ENABLED is off: the slide lessons will not launch.")

        created = []
        try:
            with transaction.atomic(), rls.bypass():
                try:
                    tenant_obj = Tenant.objects.get(pk=tenant)
                except Tenant.DoesNotExist as err:
                    raise CommandError(f"No tenant with id '{tenant}'.") from err
                member = self._author(tenant_obj, author)

                quiz, _ = Quiz.objects.get_or_create(tenant=tenant_obj, title=QUIZ_TITLE)
                quiz.questions = questions
                quiz.pass_threshold = pass_pct
                quiz.max_attempts = None
                quiz.save()

                course, _ = Course.objects.get_or_create(
                    tenant=tenant_obj,
                    title=COURSE_TITLE,
                    defaults={"status": PublishStatus.DRAFT, "created_by": member},
                )
                course.description = course_description(total, passing)
                course.tags = ["forklift", "osha-1910.178", "classroom", "instructor-led"]
                try:
                    versioning.stamp(course, Path(source))
                except versioning.VersionError as err:
                    raise CommandError(f"Version files in {source}: {err}") from err
                if publish:
                    course.status = PublishStatus.PUBLISHED
                course.save()

                for spec, raw in decks:
                    lesson = self._lesson(
                        tenant_obj,
                        course,
                        f"Module {spec['n']:02d} · {spec['name']}",
                        spec["n"],
                        {
                            "title": LESSON_TITLE,
                            "order": 1,
                            "content_type": "scorm",
                            "scorm_version": "1.2",
                            "external_url": "",
                            "estimated_minutes": spec["minutes"],
                            "framework_tags": citations(spec["osha"]),
                            "key_points": [
                                {"title": f"Rule {i}", "body": text}
                                for i, text in enumerate(spec["teach"], start=1)
                            ],
                            "quiz": None,
                        },
                    )
                    title = f"Forklift classroom · Module {spec['n']:02d} · {spec['name']}"
                    package = self._package(tenant_obj, member, lesson, title, raw)
                    if package:
                        created.append(package.pk)

                self._lesson(
                    tenant_obj,
                    course,
                    QUIZ_MODULE,
                    len(decks) + 1,
                    {
                        "title": QUIZ_TITLE,
                        "order": 1,
                        "content_type": "quiz",
                        "estimated_minutes": 20,
                        "framework_tags": ["29 CFR 1910.178(l)(3)"],
                        "key_points": [],
                        "quiz": quiz,
                    },
                )
        except storage.StorageUnavailable as err:
            raise CommandError(f"Package storage is unavailable: {err.detail}") from err

        if created and not no_process:
            # The worker takes five packages per run.
            for _ in range(len(created) // 5 + 3):
                with rls.bypass():
                    waiting = Package.objects.filter(
                        pk__in=created,
                        status__in=[Package.Status.PENDING, Package.Status.PROCESSING],
                    ).exists()
                if not waiting:
                    break
                call_command("process_scorm", stdout=self.stdout)

        with rls.bypass():
            states = list(
                Binding.objects.filter(lesson__module__course=course)
                .order_by("lesson__module__order")
                .values_list("lesson__module__title", "package__status")
            )
        for module_title, status in states:
            self.stdout.write(f"  {module_title}: package {status}")
        self.stdout.write(
            f"'{COURSE_TITLE}' for {tenant}: {len(decks)} slide lessons "
            f"({len(created)} new packages), quiz {total} questions, pass "
            f"{passing}/{total} ({course.status})"
        )
        refile(self, tenant_obj)

    def _author(self, tenant: Tenant, email: str | None) -> Member:
        staff = Member.objects.filter(tenant=tenant, status=Member.Status.ACTIVE)
        if email:
            member = staff.filter(email__iexact=email).first()
            if member is None:
                raise CommandError(f"No active member '{email}' in tenant '{tenant.pk}'.")
            return member
        for role in (Role.TENANT_ADMIN, Role.INSTRUCTOR):
            member = staff.filter(role=role).order_by("created_at").first()
            if member:
                return member
        raise CommandError(
            f"Tenant '{tenant.pk}' has no active admin or instructor to own the packages. "
            "Create one, or pass --author."
        )

    def _lesson(self, tenant, course, module_title: str, order: int, spec: dict) -> Lesson:
        module, _ = Module.objects.get_or_create(tenant=tenant, course=course, title=module_title)
        module.label = "Knowledge check" if spec["content_type"] == "quiz" else "Live classroom"
        module.order = order
        module.save()
        lesson, _ = Lesson.objects.get_or_create(
            tenant=tenant,
            module=module,
            title=spec["title"],
            defaults={"content_type": spec["content_type"]},
        )
        for field, value in spec.items():
            setattr(lesson, field, value)
        lesson.save()
        return lesson

    def _package(self, tenant, member, lesson, title: str, raw: bytes) -> Package | None:
        """Store the deck as a real upload does and bind it. None when it is unchanged."""
        sha = hashlib.sha256(raw).hexdigest()
        binding = Binding.objects.select_related("package").filter(lesson=lesson).first()
        if binding and binding.package.sha256 == sha and binding.package.status in LIVE:
            return None
        package = Package(tenant=tenant, created_by=member, title=title, sha256=sha)
        storage.put(storage.key_for(package.tenant_id, package.pk, "upload.zip"), raw)
        package.save()
        record(
            action="standards.package.uploaded",
            actor=member,
            tenant=tenant,
            target=package,
            sha256=sha,
        )
        if binding is None:
            Binding.objects.create(tenant=tenant, lesson=lesson, package=package)
        else:
            old = binding.package
            Launch.objects.filter(binding=binding).update(revoked=True)
            binding.package = package
            binding.save(update_fields=["package"])
            shared = Binding.objects.filter(package=old).exists()
            if not shared and old.status != Package.Status.PROCESSING:
                old.status = Package.Status.ARCHIVED
                old.save(update_fields=["status", "updated_at"])
        record(
            action="standards.package.attached",
            actor=member,
            tenant=tenant,
            target=lesson,
            package=str(package.pk),
        )
        return package
