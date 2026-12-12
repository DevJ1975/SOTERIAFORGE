"""Create (or refresh) the sales demo tenant: a made-up company with courses, people,
a training matrix and a few weeks of believable training history.

    python manage.py seed_showcase [--tenant demo] \\
        [--au-url https://<sim origin>/index.html] [--skip-classroom] [--no-process] \\
        [--reset-passwords]

Safe for production, unlike `seed_demo`:

- Every account gets its own random password (or PIN), printed once when the account is
  created or with `--reset-passwords`. Nothing shares a well-known secret.
- The tenant is marked `plan = "demo"`. The command refuses to touch an existing tenant
  that isn't, so it can never write into a customer's tenant.
- Emails use the reserved `.example` domain, which never delivers, and the tenant's
  training matrix notices are switched off.
- Platform totals in the superadmin dashboard leave demo tenants out.

What it loads: the forklift demo course (`seed_forklift_demo`; Coach Ray's lessons need
`--au-url`), the instructor-led forklift classroom course (`seed_forklift_classroom`,
unless `--skip-classroom`), and two short courses of the demo company's own (HazCom and
LOTO awareness, in `apps/tenants/showcase.py`). Then people, positions, enrollments from the
matrix, and history: lessons done, quiz attempts (graded by the real grader), XP, streaks,
badges, practical evaluations and crews, dated relative to today.

Idempotent. History is only written for enrollments that have none, so a rerun leaves it
alone. It can't be rewritten in place (XP events and practical evaluations are
append-only), so when the dates have aged too far, seed a fresh tenant under a new id
(`--tenant demo2`) and suspend the old one.
"""

import csv
import random
import secrets
from datetime import UTC, datetime, timedelta

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Member, Role
from apps.accounts.services import generate_pin
from apps.assessments.grading import grade, parse_questions
from apps.assessments.models import Quiz, QuizAttempt
from apps.builder import deck as rules
from apps.games.models import Game
from apps.games.validation import card_game_errors
from apps.gamification import badges
from apps.gamification.awards import XP_PER_QUIZ_POINT, award_lesson
from apps.gamification.badges import ensure_default_badges
from apps.gamification.models import (
    Cohort,
    Crew,
    CrewMembership,
    Section,
)
from apps.learning.models import (
    Course,
    Enrollment,
    Lesson,
    LessonProgress,
    Module,
    PublishStatus,
)
from apps.learning.progress import course_progress
from apps.practical.models import PracticalEvaluation, TruckType
from apps.practical.skills import SKILL_IDS
from apps.standards.management.commands.seed_forklift_demo import DATA as FORKLIFT_DATA
from apps.standards.management.commands.seed_forklift_demo import load_course, publish_deck
from apps.tenants import demo, rls, showcase
from apps.tenants.models import DEMO_PLAN, Tenant
from apps.tenants.modules import default_modules
from apps.workforce import services as workforce
from apps.workforce.models import (
    EmployeeProfile,
    MatrixSettings,
    NotifyPolicy,
    Position,
    PositionAssignment,
    PositionRequirement,
)

CLASSROOM_TITLE = "Forklift Operator: Classroom (Warehouse)"
PASSWORD_BYTES = 9  # 12 URL-safe characters
HISTORY_DAYS = 200  # history for long-serving staff starts this many days back


def new_password() -> str:
    return secrets.token_urlsafe(PASSWORD_BYTES)


def responses_for(questions: list[dict], score: int, rng: random.Random) -> list[dict]:
    """Answers that get about `score` percent: right ones as the key says, wrong ones
    plausibly wrong. All questions here are worth one point."""
    right = round(score / 100 * len(questions))
    wrong = set(rng.sample([q["id"] for q in questions], len(questions) - right))
    out = []
    for q in questions:
        correct_ids = [o["id"] for o in q["options"] if o.get("isCorrect")]
        other_ids = [o["id"] for o in q["options"] if not o.get("isCorrect")]
        miss = q["id"] in wrong
        kind = q["type"]
        if kind in ("mcq", "true_false"):
            pick = rng.choice(other_ids) if miss else correct_ids[0]
            out.append({"questionId": q["id"], "selectedOptionIds": [pick]})
        elif kind == "multi_select":
            pick = correct_ids[:-1] if miss and len(correct_ids) > 1 else correct_ids
            if miss and len(correct_ids) == 1:
                pick = correct_ids + other_ids[:1]
            out.append({"questionId": q["id"], "selectedOptionIds": pick})
        elif kind == "ordering":
            order = list(q["answerKey"])
            if miss:
                order[0], order[1] = order[1], order[0]
            out.append({"questionId": q["id"], "order": order})
        elif kind == "matching":
            pairs = list(q["answerKey"])
            if miss:
                lefts = [p.split(":", 1)[0] for p in pairs]
                rights = [p.split(":", 1)[1] for p in pairs]
                rights = rights[1:] + rights[:1]
                pairs = [f"{left}:{right}" for left, right in zip(lefts, rights, strict=True)]
            out.append({"questionId": q["id"], "selectedOptionIds": pairs})
    return out


class Command(BaseCommand):
    help = "Create or refresh the sales demo tenant (safe for production)."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", default="demo", help="Tenant id (subdomain)")
        parser.add_argument(
            "--au-url",
            default="",
            help="The forklift simulator's Forge WebGL index.html, for Coach Ray's lessons",
        )
        parser.add_argument(
            "--skip-classroom", action="store_true", help="Leave out the SCORM classroom course"
        )
        parser.add_argument(
            "--no-process",
            action="store_true",
            help="Leave the classroom packages for the scheduled SCORM worker",
        )
        parser.add_argument(
            "--logins-csv",
            default="",
            help="Also write every new password or PIN to this CSV file (for a sign-in sheet)",
        )
        parser.add_argument(
            "--reset-passwords",
            action="store_true",
            help="Give every demo account a new password (or PIN) and print them",
        )

    def handle(self, *args, tenant, au_url, skip_classroom, no_process, **options):
        self.rng = random.Random(f"showcase:{tenant}")  # noqa: S311  (made-up history)
        self.now = timezone.now()
        self.today = self.now.astimezone(UTC).date()
        self.secrets: list[tuple[str, str, str, str]] = []

        tenant_obj = self._tenant(tenant)
        with transaction.atomic(), rls.bypass():
            people = self._people(tenant_obj, options["reset_passwords"])
        # Shown now, before the slow course loading: the passwords are already saved.
        self._print_logins(tenant_obj, people, options["logins_csv"])

        call_command(
            "seed_forklift_demo", tenant=tenant, au_url=au_url, publish=True, stdout=self.stdout
        )
        if not skip_classroom:
            call_command(
                "seed_forklift_classroom",
                tenant=tenant,
                publish=True,
                author=people["admin"].email,
                no_process=no_process,
                stdout=self.stdout,
            )

        with transaction.atomic(), rls.bypass():
            courses = self._courses(tenant_obj)
            self._matrix(tenant_obj, courses, people)
            written = self._history(tenant_obj, courses, people)
            self._practicals(tenant_obj, courses, people)
            self._crews(tenant_obj, people)
            # What "Reset demo" puts back: these passwords, and this content as loaded.
            demo.save_baseline(tenant_obj, refresh_credentials=bool(self.secrets), restamp=True)

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo tenant '{tenant}' ({showcase.COMPANY}) ready: {len(people)} people, "
                f"{len(courses)} courses, history written for {written} enrollments."
            )
        )

    # --- tenant -------------------------------------------------------------------------
    def _tenant(self, tenant_id: str) -> Tenant:
        with rls.bypass():
            tenant = Tenant.objects.filter(pk=tenant_id).first()
            if tenant is not None and tenant.plan != DEMO_PLAN:
                raise CommandError(
                    f"Tenant '{tenant_id}' exists and isn't a demo tenant (plan "
                    f"'{tenant.plan}'). Pick another --tenant."
                )
            if tenant is None:
                tenant = Tenant(
                    id=tenant_id,
                    name=showcase.COMPANY,
                    status=Tenant.Status.ACTIVE,
                    plan=DEMO_PLAN,
                    branding={"colors": dict(showcase.BRAND_COLORS)},
                    modules=default_modules(),
                )
                tenant.full_clean()
                tenant.save()
            ensure_default_badges(tenant)
            # No reminder emails, supervisor copies or admin digests from a demo.
            MatrixSettings.objects.update_or_create(
                tenant=tenant,
                defaults={
                    "notify_employee": False,
                    "notify_supervisor": NotifyPolicy.NEVER,
                    "admin_digest": False,
                },
            )
        return tenant

    # --- people -------------------------------------------------------------------------
    def _people(self, tenant: Tenant, reset: bool) -> dict[str, Member]:
        people = {}
        for spec in showcase.STAFF + showcase.LEARNERS:
            email = f"{spec['email']}@{showcase.EMAIL_DOMAIN}" if spec.get("email") else ""
            username = spec.get("username", "")
            lookup = {"email": email} if email else {"username": username}
            member = Member.objects.filter(tenant=tenant, **lookup).first()
            created = member is None
            if created:
                member = Member(tenant=tenant, email=email, username=username)
            member.display_name = spec["name"]
            member.role = spec.get("role", Role.LEARNER)
            member.status = Member.Status.ACTIVE
            member.avatar = f"preset:{spec['avatar']}" if spec.get("avatar") else ""
            if created or reset:
                if username:
                    secret = generate_pin()
                    member.set_pin(secret)
                else:
                    secret = new_password()
                    member.set_password(secret)
                self.secrets.append((spec, member, email or username, secret))
            member.save()
            people[spec["key"]] = member
        return people

    # --- courses ------------------------------------------------------------------------
    def _courses(self, tenant: Tenant) -> dict[str, Course]:
        courses = {}
        forklift_title = load_course(FORKLIFT_DATA)["title"]
        courses[showcase.FORKLIFT] = Course.objects.get(tenant=tenant, title=forklift_title)
        classroom = Course.objects.filter(tenant=tenant, title=CLASSROOM_TITLE).first()
        if classroom:
            courses[showcase.CLASSROOM] = classroom
        for key, spec in showcase.COURSES.items():
            courses[key] = self._own_course(tenant, spec)
        return courses

    def _own_course(self, tenant: Tenant, spec: dict) -> Course:
        course, _ = Course.objects.get_or_create(
            tenant=tenant, title=spec["title"], defaults={"status": PublishStatus.DRAFT}
        )
        course.description = spec["description"]
        course.summary = spec["summary"]
        course.tags = spec["tags"]
        course.status = PublishStatus.PUBLISHED
        course.save()
        for module_order, module_spec in enumerate(spec["modules"], start=1):
            module, _ = Module.objects.get_or_create(
                tenant=tenant, course=course, title=module_spec["title"]
            )
            module.order = module_order
            module.save()
            order = 0
            deck = module_spec.get("slides")
            if deck:
                order += 1
                slides_lesson, _ = Lesson.objects.get_or_create(
                    tenant=tenant,
                    module=module,
                    title=deck["title"],
                    defaults={"content_type": "slides"},
                )
                slides_lesson.content_type = "slides"
                slides_lesson.order = order
                slides_lesson.estimated_minutes = deck["minutes"]
                slides_lesson.xp_reward = deck["xp"]
                slides_lesson.framework_tags = deck["tags"]
                slides_lesson.transcript = "\n\n".join(
                    s["title"]
                    + "\n"
                    + "\n".join(
                        b.get("text", "") or "\n".join(b.get("items", [])) for b in s["blocks"]
                    )
                    for s in deck["slides"]
                )
                slides_lesson.save()
                publish_deck(
                    tenant,
                    slides_lesson,
                    {"format": rules.format_version(), "slides": deck["slides"]},
                )

            for game_spec in module_spec.get("games", []):
                order += 1
                errors = card_game_errors(game_spec["config"])
                if errors:
                    raise CommandError(f"Activity '{game_spec['title']}' is invalid: {errors[0]}")
                game, _ = Game.objects.get_or_create(tenant=tenant, title=game_spec["title"])
                game.config = game_spec["config"]
                game.asset_refs = []
                game.save()
                game_lesson, _ = Lesson.objects.get_or_create(
                    tenant=tenant,
                    module=module,
                    title=game_spec["title"],
                    defaults={"content_type": "game"},
                )
                game_lesson.content_type = "game"
                game_lesson.order = order
                game_lesson.asset_ref = str(game.pk)
                game_lesson.estimated_minutes = game_spec["minutes"]
                game_lesson.xp_reward = game_spec["xp"]
                game_lesson.framework_tags = game_spec.get("tags", [])
                game_lesson.save()

            quiz_spec = module_spec["quiz"]
            quiz, _ = Quiz.objects.get_or_create(tenant=tenant, title=quiz_spec["title"])
            quiz.questions = parse_questions(quiz_spec["questions"])
            quiz.pass_threshold = quiz_spec["pass"]
            quiz.max_attempts = None
            quiz.save()
            quiz_lesson, _ = Lesson.objects.get_or_create(
                tenant=tenant,
                module=module,
                title=quiz_spec["title"],
                defaults={"content_type": "quiz"},
            )
            quiz_lesson.content_type = "quiz"
            quiz_lesson.order = order + 1
            quiz_lesson.quiz = quiz
            quiz_lesson.estimated_minutes = 3
            quiz_lesson.xp_reward = quiz_spec.get("xp", 20)
            quiz_lesson.save()
        return course

    # --- training matrix ----------------------------------------------------------------
    def _matrix(self, tenant: Tenant, courses: dict, people: dict) -> None:
        positions = {}
        for spec in showcase.POSITIONS:
            position, _ = Position.objects.get_or_create(
                tenant=tenant, code=spec["code"], defaults={"name": spec["name"]}
            )
            position.name = spec["name"]
            position.description = spec["description"]
            position.active = True
            position.save()
            positions[spec["code"]] = position
            for course_key, onboarding, offset, due, refresher in spec["requires"]:
                course = courses.get(course_key)
                if course is None:
                    continue
                PositionRequirement.objects.update_or_create(
                    tenant=tenant,
                    position=position,
                    course=course,
                    defaults={
                        "onboarding": onboarding,
                        "start_offset_days": offset,
                        "due_within_days": due,
                        "refresher_months": refresher,
                    },
                )

        admin = people["admin"]
        for spec in showcase.STAFF + showcase.LEARNERS:
            if "position" not in spec:
                continue
            member = people[spec["key"]]
            if "starts_in_days" in spec:
                start = self.today + timedelta(days=spec["starts_in_days"])
            else:
                start = self.today - timedelta(days=spec["hired_days_ago"])
            EmployeeProfile.objects.update_or_create(
                member=member,
                defaults={
                    "tenant": tenant,
                    "supervisor": people.get(spec.get("supervisor")),
                    "hire_date": start,
                },
            )
            assignment = PositionAssignment.objects.filter(
                member=member, position=positions[spec["position"]], ends_on__isnull=True
            ).first()
            if assignment is None:
                PositionAssignment.objects.create(
                    tenant=tenant,
                    member=member,
                    position=positions[spec["position"]],
                    starts_on=start,
                    assigned_by=admin,
                )
            elif assignment.starts_on != start:
                assignment.starts_on = start
                assignment.save(update_fields=["starts_on"])
            workforce.sync_member(member, today=self.today, actor=admin)

    # --- history ------------------------------------------------------------------------
    def _history(self, tenant: Tenant, courses: dict, people: dict) -> int:
        key_of = {course.pk: key for key, course in courses.items()}
        written = 0
        for spec in showcase.STAFF + showcase.LEARNERS:
            story = spec.get("story") or {}
            member = people[spec["key"]]
            for enrollment in Enrollment.objects.filter(member=member).select_related("course"):
                course_key = key_of.get(enrollment.course_id)
                if course_key not in story and course_key not in spec.get("quiz", {}):
                    continue
                if LessonProgress.objects.filter(enrollment=enrollment).exists():
                    continue
                self._course_history(enrollment, spec, course_key)
                written += 1
        return written

    def _lessons(self, course: Course) -> list[Lesson]:
        return list(
            Lesson.objects.filter(module__course=course, alternative_for__isnull=True)
            .select_related("quiz")
            .order_by("module__order", "order")
        )

    def _course_history(self, enrollment: Enrollment, spec: dict, course_key: str) -> None:
        lessons = self._lessons(enrollment.course)
        state = spec.get("story", {}).get(course_key, 0)
        recent = state == "recent"
        done = len(lessons) if state in ("done", "recent") else min(int(state), len(lessons))
        scores = list(spec.get("quiz", {}).get(course_key, []))

        start = enrollment.created_at
        hired = spec.get("hired_days_ago")
        if hired is not None:
            # Long-serving staff show their latest round, inside the refresher window.
            start = self.now - timedelta(days=min(hired, HISTORY_DAYS)) + timedelta(hours=2)
        latest = self.now - timedelta(hours=20)
        if recent:
            # Finished in the last few days: this week's crew leaderboard has movement.
            start = self.now - timedelta(days=self.rng.randint(2, 6))
        # A finished course took a few days; one in progress runs up to yesterday.
        span = latest - start
        if state == "done":
            span = min(span, timedelta(days=2 + len(lessons) // 2))
        if recent:
            span = timedelta(hours=1)
        steps = max(1, done + (1 if scores and done < len(lessons) else 0))

        def when(i: int) -> datetime:
            at = start + span * (i + 1) / (steps + 1)
            if not recent:
                at = at.replace(hour=13 + self.rng.randint(0, 4), minute=self.rng.randint(0, 59))
            return min(at, latest)

        last_at = None
        for i, lesson in enumerate(lessons):
            completes = i < done
            if lesson.content_type == "quiz" and lesson.quiz_id and (completes or scores):
                attempts = scores or [self.rng.choice([80, 90, 100])]
                at = when(i)
                passed = self._quiz(enrollment, lesson, attempts, at)
                if completes and passed:
                    self._complete(enrollment, lesson, at, passed)
                last_at = at
                if not completes:
                    break
                continue
            if not completes:
                break
            at = when(i)
            self._complete(enrollment, lesson, at, None)
            last_at = at

        if last_at:
            Enrollment.objects.filter(pk=enrollment.pk).update(last_activity_at=last_at)

    def _quiz(self, enrollment, lesson, scores: list[int], at: datetime):
        """Record the attempts; returns the grade of the passing one, or None."""
        quiz = lesson.quiz
        questions = quiz.questions
        winning = None
        for number, score in enumerate(scores, start=1):
            responses = responses_for(questions, score, self.rng)
            result = grade(questions, responses, quiz.pass_threshold)
            attempt = QuizAttempt.objects.create(
                tenant=enrollment.tenant,
                enrollment=enrollment,
                lesson=lesson,
                quiz=quiz,
                number=number,
                cycle=enrollment.cycle,
                responses=responses,
                earned_points=result.earned_points,
                total_points=result.total_points,
                score_pct=result.score_pct,
                passed=result.passed,
                per_question=result.per_question_json(),
            )
            taken = at - timedelta(days=len(scores) - number, minutes=7)
            QuizAttempt.objects.filter(pk=attempt.pk).update(created_at=taken)
            if result.passed:
                winning = result
                break
        return winning

    def _complete(self, enrollment, lesson, at: datetime, result) -> None:
        progress, _ = LessonProgress.objects.get_or_create(
            enrollment=enrollment, lesson=lesson, defaults={"tenant_id": enrollment.tenant_id}
        )
        progress.completed_at = at
        progress.score = result.score_pct if result else None
        progress.save()
        enrollment.refresh_from_db()
        total, finished = course_progress(enrollment)
        enrollment.progress_pct = (
            100 if finished >= total else min(99, int(finished * 100 / total + 0.5))
        )
        if finished >= total and enrollment.completed_at is None:
            enrollment.completed_at = at
        enrollment.last_activity_at = at
        enrollment.save()
        extra = result.earned_points * XP_PER_QUIZ_POINT if result else 0
        award_lesson(enrollment=enrollment, lesson=lesson, extra_xp=extra, now=at)
        badges.evaluate(tenant=enrollment.tenant, member=enrollment.member, now=at)

    # --- practical evaluations ----------------------------------------------------------
    def _practicals(self, tenant: Tenant, courses: dict, people: dict) -> None:
        evaluator = people["marcus"]
        forklift = courses[showcase.FORKLIFT]
        for spec in showcase.LEARNERS:
            outcome = spec.get("practical")
            if not outcome:
                continue
            member = people[spec["key"]]
            if PracticalEvaluation.objects.filter(operator=member).exists():
                continue
            enrollment = Enrollment.objects.filter(member=member, course=forklift).first()
            trained = (
                enrollment.completed_at if enrollment and enrollment.completed_at else self.now
            )
            trained_on = trained.astimezone(UTC).date()
            evaluated_on = min(trained_on + timedelta(days=2), self.today)
            needs = set() if outcome == "pass" else set(outcome)
            skills = {
                skill_id: {
                    "result": "needs_practice" if skill_id in needs else "pass",
                    "note": "Re-check next week." if skill_id in needs else "",
                }
                for skill_id in SKILL_IDS
            }
            PracticalEvaluation.objects.create(
                tenant=tenant,
                operator=member,
                evaluator=evaluator,
                course=forklift,
                truck_type=TruckType.COUNTERBALANCE_SIT_DOWN,
                truck_model="5,000 lb LP counterbalance, unit 14",
                site="Dock B",
                training_date=trained_on,
                evaluation_date=evaluated_on,
                skills=skills,
                notes="" if not needs else "Good start. Practise rack work and the dock plate.",
            )

    # --- crews --------------------------------------------------------------------------
    def _crews(self, tenant: Tenant, people: dict) -> None:
        cohort, _ = Cohort.objects.get_or_create(
            tenant=tenant,
            name=showcase.COHORT,
            defaults={
                "starts_on": self.today - timedelta(days=60),
                "ends_on": self.today + timedelta(days=60),
                "created_by": people["admin"],
            },
        )
        section, _ = Section.objects.get_or_create(tenant=tenant, cohort=cohort, name="Sparks DC")
        for crew_name, keys in showcase.CREWS.items():
            crew, _ = Crew.objects.get_or_create(
                tenant=tenant, cohort=cohort, section=section, name=crew_name
            )
            for n, key in enumerate(keys):
                CrewMembership.objects.update_or_create(
                    cohort=cohort,
                    member=people[key],
                    defaults={"tenant": tenant, "crew": crew, "is_lead": n == 0},
                )

    # --- output -------------------------------------------------------------------------
    def _print_logins(self, tenant: Tenant, people: dict, csv_path: str = "") -> None:
        if not self.secrets:
            self.stdout.write("Passwords unchanged (run with --reset-passwords to issue new ones).")
            return
        self.stdout.write(f"\nSign-in details for tenant '{tenant.pk}' (shown once):")
        for spec, _member, login, secret in self.secrets:
            if not spec.get("login"):
                continue
            kind = "PIN" if "@" not in login else "password"
            self.stdout.write(f"  {spec['login']:50} {login:38} {kind}: {secret}")
        others = [s for s in self.secrets if not s[0].get("login")]
        if others and not csv_path:
            self.stdout.write(
                f"  ({len(others)} other demo people got random passwords; --logins-csv lists all.)"
            )
        if csv_path:
            self._write_csv(tenant, csv_path)

    def _write_csv(self, tenant: Tenant, path: str) -> None:
        root = settings.ROOT_DOMAIN
        positions = {p["code"]: p["name"] for p in showcase.POSITIONS}
        with open(path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                [
                    "Name",
                    "Role",
                    "Position",
                    "Demo use",
                    "Sign in at",
                    "Email or username",
                    "Password or PIN",
                    "Kind",
                ]
            )
            for spec, member, login, secret in self.secrets:
                staff = member.role in (Role.TENANT_ADMIN, Role.INSTRUCTOR)
                host = f"{tenant.pk}.admin.{root}" if staff else f"{tenant.pk}.{root}"
                url = f"https://{host}/login" + ("?mode=pin" if member.username else "")
                writer.writerow(
                    [
                        member.display_name,
                        member.get_role_display(),
                        positions.get(spec.get("position"), ""),
                        spec.get("login", ""),
                        url,
                        login,
                        secret,
                        "PIN" if member.username else "Password",
                    ]
                )
        self.stdout.write(f"Wrote {len(self.secrets)} sign-ins to {path}.")
