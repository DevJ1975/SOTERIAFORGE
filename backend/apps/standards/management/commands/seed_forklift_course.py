"""Load the Forklift Simulator courses for a tenant, from the simulator's own files.

    python manage.py seed_forklift_course --tenant <id> [--source <ForkliftSim>/Classroom] \\
        --au-url https://games.<root>/forklift/<version>/index.html [--publish]

Plan: docs/forklift-sim-plan.md (sections 3 and 4). Two courses:

- **Forklift Operator: Warehouse.** Coach Ray's ten lessons (Unity, not scored), modules
  1-10 (one Unity lesson each: the briefing as key points and tags, the shift, and the
  debrief the player shows), the 30-question knowledge quiz, and the warehouse-only
  Simulator Skills Check.
- **Forklift Operator: Yard and Rail.** Modules 11-15 and the full four-leg Skills Check.

Every scored lesson gets its forge-sim scenario, so the server scores its runs. Sources,
all written by the simulator (ForkliftSim > Forge > Export course data):
`course.json` (modules), `forge-course.json` (Ray lessons, quiz) and
`forge-scenarios/<run>.scenario.json`.

Every scored lesson is also a Forge Arcade cabinet (docs/arcade.md), category
`equipment`, content key `forklift/<run>`. Cabinets play as practice until
`forge-course.json` carries an approved `review` (status approved, reviewer, credential,
reviewedOn), the same gate as a content pack.

Idempotent: matched by tenant + title (lessons by module + title). Courses are created as
drafts; `--publish` publishes them. The simulator is part of formal instruction only:
the course descriptions say it does not certify an operator.
"""

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from rest_framework.exceptions import APIException, ValidationError

from apps.arcade import registry
from apps.assessments.grading import MalformedQuiz, parse_questions
from apps.assessments.models import Quiz
from apps.games import sim
from apps.learning import versioning
from apps.learning.models import Course, Lesson, Module, PublishStatus
from apps.library.packs import review_approved
from apps.standards.models import Scenario
from apps.tenants import rls
from apps.tenants.models import Tenant

from .seed_forklift_demo import refile

# A copy of the simulator's export (ForkliftSim > Forge > Export course data, 2026-11-27),
# so the server can load the courses without the simulator's files.
DATA = Path(settings.BASE_DIR) / "data" / "forklift_course"
WAREHOUSE = "Forklift Operator: Warehouse"
YARD = "Forklift Operator: Yard and Rail"
QUIZ_TITLE = "Forklift knowledge quiz"
DOES_NOT_CERTIFY = (
    " A simulator course: part of formal instruction under 29 CFR 1910.178(l)(2)(ii). It does "
    "not certify an operator. Your employer trains you on the truck you will drive and "
    "evaluates you in the workplace before certifying you."
)
DESCRIPTIONS = {
    WAREHOUSE: "Learn the truck with Coach Ray, then work ten warehouse shifts, each built "
    "on one safety rule, and finish with the knowledge quiz and the Simulator Skills Check."
    + DOES_NOT_CERTIFY,
    YARD: "Five outdoor shifts: the yard, flatbeds, night work and rail crossings, then the "
    "full four-leg Simulator Skills Check." + DOES_NOT_CERTIFY,
}
OPTION_IDS = "abcdefgh"
ARCADE_CATEGORY = "equipment"
SEED_PACK = "seed"  # ArcadeGame.pack for cabinets a seed command loads, not a content pack
ARCADE_TITLES = {
    "skills-wh": "Skills Check: Warehouse",
    "skills": "Skills Check: Warehouse, Yard and Rail",
}


def content_key(run: str) -> str:
    return f"forklift/{run}"


def _title(caps: str) -> str:
    """`PICK UP A LOAD` -> `Pick up a load`."""
    return caps[:1].upper() + caps[1:].lower()


def _read(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as err:
        raise CommandError(f"Missing {path}. Export it from the simulator first.") from err
    except json.JSONDecodeError as err:
        raise CommandError(f"{path} is not valid JSON: {err}") from err


def cfr(citation: str) -> str:
    """`1910.178(n)(4)` or `29 CFR 1910.178(n)(4)` -> `29 CFR 1910.178(n)(4)`."""
    citation = citation.strip()
    return citation if citation.upper().startswith("29 CFR") else f"29 CFR {citation}"


def quiz_questions(quiz: dict) -> list[dict]:
    """The simulator's quiz in the platform's question format, keys and reasons kept."""
    questions = []
    for i, q in enumerate(quiz["questions"], start=1):
        options = [
            {"id": OPTION_IDS[k], "text": text, **({"isCorrect": True} if k == q["a"] else {})}
            for k, text in enumerate(q["o"])
        ]
        why = f"{q['why']} [29 CFR 1910.178{q['osha']}]" if q.get("osha") else q["why"]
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


def module_lesson(module: dict, au_url: str) -> dict:
    """One module: briefing (key points, OSHA tag), the shift, and the debrief the player shows."""
    points = [{"title": "Objective", "body": module["objective"]}]
    points += [{"title": f"Rule {i}", "body": text} for i, text in enumerate(module["teach"], 1)]
    points += [
        {"title": "In the simulator", "body": f"{module['sim']} Strikes: {module['strike']}"},
        {"title": "On your own truck", "body": module["real"]},
    ]
    points += [{"title": "After the run, think about", "body": q} for q in module["debrief"]]
    n = module["n"]
    return {
        "title": f"Module {n:02d} · {module['name']}",
        "order": n,
        "content_type": "unity",
        "external_url": f"{au_url}?run=m{n:02d}",
        "estimated_minutes": round(module["min"]) + 5,
        "framework_tags": [cfr(module["osha"])],
        "key_points": points,
        "run": f"m{n:02d}",
    }


class Command(BaseCommand):
    help = "Load (or refresh) the Forklift Simulator courses for a tenant."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", required=True, help="Tenant id (slug)")
        parser.add_argument(
            "--source",
            default=str(DATA),
            help="The simulator's Classroom folder (exported files). Default: the copy in "
            "backend/data/forklift_course.",
        )
        parser.add_argument(
            "--au-url",
            required=True,
            help="The Forge WebGL build's index.html, on its own origin (no query string)",
        )
        parser.add_argument("--publish", action="store_true", help="Publish both courses")

    def handle(self, *args, tenant, source, au_url, publish, **options):
        root = Path(source)
        modules = {m["n"]: m for m in _read(root / "course.json")["modules"]}
        extra = _read(root / "forge-course.json")
        if "?" in au_url or not au_url.startswith(("https://", "http://")):
            raise CommandError("--au-url must be an absolute URL with no query string.")
        try:
            questions = parse_questions(quiz_questions(extra["quiz"]))
        except (MalformedQuiz, KeyError, IndexError) as err:
            raise CommandError(f"The simulator's quiz is malformed: {err}") from err
        total = len(questions)
        pass_pct = round(extra["quiz"]["passMark"] * 100 / total) if total else 80

        ranked = review_approved(extra.get("review"))
        scenarios = {}
        for run in [f"m{n:02d}" for n in modules] + ["skills", "skills-wh"]:
            data = _read(root / "forge-scenarios" / f"{run}.scenario.json")
            try:
                sim.validate_scenario(data)
            except ValidationError as err:
                raise CommandError(f"Scenario {run} is not playable: {err.detail}") from err
            except APIException as err:
                raise CommandError(
                    "forge_sim isn't installed here, so the scenarios can't be checked or "
                    "scored. Build it first (rust/README.md)."
                ) from err
            scenarios[run] = data

        ray = [
            {
                "title": f"Coach Ray {r['n']:02d} · {_title(r['name'])}",
                "order": r["n"],
                "content_type": "unity",
                "external_url": f"{au_url}?run={r['run']}",
                "estimated_minutes": 5,
                "framework_tags": [],
                "key_points": [],
                "run": None,
            }
            for r in extra["rayLessons"]
        ]
        warehouse = [module_lesson(modules[n], au_url) for n in sorted(modules) if n <= 10]
        yard = [module_lesson(modules[n], au_url) for n in sorted(modules) if n > 10]

        def skills_check(run: str, legs: str) -> dict:
            return {
                "title": "Simulator Skills Check",
                "order": 1,
                "content_type": "unity",
                "external_url": f"{au_url}?run={run}",
                "estimated_minutes": 25,
                "framework_tags": ["29 CFR 1910.178(l)(2)(ii)"],
                "key_points": [
                    {"title": "Legs", "body": legs},
                    {
                        "title": "Scoring",
                        "body": "You start at 100. Most errors cost 10 points, minor ones 5. "
                        "A critical error stops the check. Pass: 80 or more with no critical "
                        "error. There is no bonus for speed.",
                    },
                    {
                        "title": "What it is not",
                        "body": "A simulator result. Your trainer still evaluates you on the "
                        "real truck in your workplace.",
                    },
                ],
                "run": run,
            }

        with transaction.atomic(), rls.bypass():
            try:
                tenant_obj = Tenant.objects.get(pk=tenant)
            except Tenant.DoesNotExist as err:
                raise CommandError(f"No tenant with id '{tenant}'.") from err

            quiz, _ = Quiz.objects.get_or_create(tenant=tenant_obj, title=QUIZ_TITLE)
            quiz.questions = questions
            quiz.pass_threshold = pass_pct
            quiz.max_attempts = None
            quiz.save()

            plan = {
                WAREHOUSE: [
                    ("Learn the truck with Coach Ray", ray),
                    ("Warehouse shifts", warehouse),
                    (
                        "Knowledge quiz",
                        [
                            {
                                "title": QUIZ_TITLE,
                                "order": 1,
                                "content_type": "quiz",
                                "estimated_minutes": 20,
                                "framework_tags": ["29 CFR 1910.178(l)(3)"],
                                "key_points": [],
                                "quiz": quiz,
                                "run": None,
                            }
                        ],
                    ),
                    (
                        "Simulator Skills Check",
                        [
                            skills_check(
                                "skills-wh",
                                "Warehouse at night, blocked view, dock and trailer: back to back.",
                            )
                        ],
                    ),
                ],
                YARD: [
                    ("Yard and rail shifts", yard),
                    (
                        "Simulator Skills Check",
                        [
                            skills_check(
                                "skills",
                                "Warehouse at night, blocked view, dock and trailer, then yard "
                                "and rail at night: back to back.",
                            )
                        ],
                    ),
                ],
            }
            counts = {}
            cabinets = set()
            for course_title, sections in plan.items():
                course, _ = Course.objects.get_or_create(
                    tenant=tenant_obj, title=course_title, defaults={"status": PublishStatus.DRAFT}
                )
                course.description = DESCRIPTIONS[course_title]
                course.tags = ["forklift", "osha-1910.178", "simulator"]
                # Both courses come from the same export, so they share its version
                # (backend/data/forklift_course/VERSION and CHANGELOG.md).
                try:
                    versioning.stamp(course, root)
                except versioning.VersionError as err:
                    raise CommandError(f"Version files in {root}: {err}") from err
                if publish:
                    course.status = PublishStatus.PUBLISHED
                course.save()
                lessons = 0
                for order, (module_title, specs) in enumerate(sections, start=1):
                    module, _ = Module.objects.get_or_create(
                        tenant=tenant_obj, course=course, title=module_title
                    )
                    module.order = order
                    module.save()
                    for spec in specs:
                        spec = dict(spec)
                        run = spec.pop("run")
                        if run:
                            spec["content_key"] = content_key(run)
                        lesson, _ = Lesson.objects.get_or_create(
                            tenant=tenant_obj,
                            module=module,
                            title=spec["title"],
                            defaults={"content_type": spec["content_type"]},
                        )
                        for field, value in spec.items():
                            setattr(lesson, field, value)
                        lesson.save()
                        if run:
                            Scenario.objects.update_or_create(
                                lesson=lesson,
                                defaults={"tenant": tenant_obj, "data": scenarios[run]},
                            )
                            registry.register(
                                key=lesson.content_key,
                                title=ARCADE_TITLES.get(run, lesson.title),
                                category=ARCADE_CATEGORY,
                                kind="procedure",
                                ranked=ranked,
                                scenario=scenarios[run],
                                pack=SEED_PACK,
                                version=str(extra.get("version", "")),
                            )
                            cabinets.add(lesson.content_key)
                        lessons += 1
                counts[course_title] = (course.status, lessons)

        for title, (status, lessons) in counts.items():
            self.stdout.write(f"'{title}' for {tenant}: {lessons} lessons ({status})")
        self.stdout.write(
            f"Arcade: {len(cabinets)} forklift cabinets "
            f"({'ranked' if ranked else 'practice until a reviewer signs them off'})"
        )
        refile(self, tenant_obj)
