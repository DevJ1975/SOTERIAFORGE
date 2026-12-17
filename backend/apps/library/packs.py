"""Content packs: lesson content as data, compiled and loaded into the course library.

A pack is one JSON file (content/packs/*.json, docs/content-packs.md) that an author,
human or Claude, writes in plain terms: the steps of a procedure in order, the unsafe
actions a learner might pick instead, the hazards a run can start with, quiz items.
`compile_pack` turns it into what the platform runs: forge-sim scenarios (format 2), the
presentation the data-driven Unity player shows, and server-graded quizzes. `import_pack`
upserts the result into the library tenant, where superadmins share it to customers.

- **Stable identity.** Every course, module and lesson has a `content_key` built from
  the pack and its slugs, so re-importing updates in place and never duplicates. Lessons
  dropped from a pack are reported, not deleted: learners' records protect them.
- **One player.** Every simulator and arcade-quiz lesson points at the same Unity
  build (`--au-url`); the lesson's scenario and presentation are its content.
- **Review gate.** Safety content is drafted, then signed off by a qualified reviewer.
  A pack without an approved review imports as drafts and cannot be published, and its
  games are not ranked on the arcade boards.
- **Validated twice.** The compiler checks the authoring rules; forge-sim's validator,
  the one the server scores with, checks every scenario.
"""

import hashlib
import json
import re
from dataclasses import dataclass, field

from django.db import transaction
from rest_framework.exceptions import ValidationError

from apps.assessments.grading import MalformedQuiz, parse_questions
from apps.assessments.models import Quiz
from apps.games import sim
from apps.learning.models import Course, Lesson, Module, PublishStatus

from . import presentation as shown

PACK_FORMAT = 1
CATEGORIES = ("construction", "general-industry", "equipment", "cross-industry")
LESSON_KINDS = ("procedure", "arcade-quiz", "quiz")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
OPTION_IDS = "abcdefgh"
DEFAULT_PASS = 80
DEFAULT_PENALTY = 10
DEFAULT_HAZARD_POINTS = 20
DISCLAIMER = (
    "Practice content, part of formal instruction only. It does not replace site-specific, "
    "hands-on training, a competent or qualified person's duties under the cited standard, "
    "or your employer's evaluation and authorization."
)


class PackError(ValidationError):
    """An authoring problem in a pack, reported with where it is."""

    def __init__(self, where: str, why: str):
        super().__init__({"pack": [f"{where}: {why}"]})


def _slug(where: str, value) -> str:
    if not isinstance(value, str) or not SLUG.match(value) or len(value) > 60:
        raise PackError(where, "needs a lowercase slug like `fall-arrest-harness` (60 chars max).")
    return value


def _str(where: str, value, *, required=True, limit=300) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()) or len(value) > limit:
        raise PackError(where, f"needs text of at most {limit} characters.")
    return value.strip()


def _int(where: str, value, default: int, low: int, high: int) -> int:
    if value is None:
        return default
    if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
        raise PackError(where, f"must be a whole number from {low} to {high}.")
    return value


def digest(value) -> str:
    """SHA-256 of canonical JSON: the identity of a scenario or a compiled lesson."""
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def review_approved(review: dict | None) -> bool:
    review = review or {}
    return review.get("status") == "approved" and all(
        isinstance(review.get(k), str) and review[k].strip()
        for k in ("reviewer", "credential", "reviewedOn")
    )


# --- compiling ---------------------------------------------------------------------
@dataclass
class CompiledLesson:
    key: str
    slug: str
    kind: str
    title: str
    order: int
    minutes: int | None
    xp: int
    framework_tags: list
    key_points: list
    ranked: bool
    scenario: dict | None = None
    presentation: dict | None = None
    quiz: dict | None = None  # {"title", "questions", "passThreshold", "maxAttempts"}
    # The lesson key this one is an accessible alternative to (docs/content-packs.md).
    alternative_of: str | None = None
    hash: str = ""


@dataclass
class CompiledModule:
    key: str
    title: str
    label: str
    order: int
    lessons: list = field(default_factory=list)


@dataclass
class CompiledCourse:
    key: str
    title: str
    description: str
    tags: list
    modules: list = field(default_factory=list)


@dataclass
class CompiledPack:
    slug: str
    version: str
    title: str
    category: str
    locale: str
    approved: bool
    review: dict
    courses: list = field(default_factory=list)

    def lessons(self):
        for course in self.courses:
            for module in course.modules:
                yield from module.lessons


def _key_points(where: str, lesson: dict, cites: list[str]) -> list[dict]:
    points = []
    for i, point in enumerate(lesson.get("keyPoints", []), 1):
        if not isinstance(point, dict):
            raise PackError(f"{where}.keyPoints[{i}]", "needs {title, body}.")
        points.append(
            {
                "title": _str(f"{where}.keyPoints[{i}].title", point.get("title"), limit=120),
                "body": _str(f"{where}.keyPoints[{i}].body", point.get("body"), limit=2000),
            }
        )
    if cites:
        points.append({"title": "Standard", "body": "; ".join(cites)})
    return points


def _procedure(where: str, key: str, lesson: dict, locale: str) -> tuple[dict, dict]:
    raw_steps = lesson.get("steps")
    if not isinstance(raw_steps, list) or not 2 <= len(raw_steps) <= 60:
        raise PackError(where, "a procedure needs 2 to 60 steps.")
    faults = lesson.get("faults", [])
    hazards = lesson.get("hazards", [])
    if not isinstance(faults, list) or not isinstance(hazards, list):
        raise PackError(where, "faults and hazards must be lists.")
    fault_ids = [_slug(f"{where}.faults[{i}].id", f.get("id")) for i, f in enumerate(faults)]

    steps, step_text, previous = [], {}, None
    for i, step in enumerate(raw_steps):
        sw = f"{where}.steps[{i}]"
        if not isinstance(step, dict):
            raise PackError(sw, "needs {id, label}.")
        step_id = _slug(f"{sw}.id", step.get("id"))
        only_when = step.get("onlyWhen")
        if only_when is not None and only_when not in fault_ids:
            raise PackError(sw, f"onlyWhen names unknown fault {only_when!r}.")
        after = step.get("after")
        if after is None:
            after = [previous] if previous else []
        if not isinstance(after, list):
            raise PackError(sw, "after must be a list of step ids.")
        steps.append({"id": step_id, "points": 0, "required": only_when is None, "after": after})
        step_text[step_id] = {
            "label": shown.text(_str(f"{sw}.label", step.get("label"), limit=200), locale),
            **({"hint": shown.text(step["hint"], locale)} if step.get("hint") else {}),
            **({"why": shown.text(step["why"], locale)} if step.get("why") else {}),
            **({"fault": only_when} if only_when else {}),
        }
        if only_when is None:  # a fault's extra step is not a prerequisite of the next step
            previous = step_id

    deductions, deduction_text = [], {}
    for i, hazard in enumerate(hazards):
        hw = f"{where}.hazards[{i}]"
        hazard_id = _slug(f"{hw}.id", hazard.get("id"))
        critical = bool(hazard.get("critical", False))
        points = _int(
            f"{hw}.points", hazard.get("points"), 0 if critical else DEFAULT_HAZARD_POINTS, 0, 100
        )
        deductions.append({"id": hazard_id, "points": points, "critical": critical})
        deduction_text[hazard_id] = {
            "label": shown.text(_str(f"{hw}.label", hazard.get("label"), limit=200), locale),
            "feedback": shown.text(
                _str(f"{hw}.feedback", hazard.get("feedback"), limit=600), locale
            ),
        }
    if not deductions:
        raise PackError(
            where,
            "list at least one unsafe action under `hazards`, so the run "
            "is a judgement and not a click-through.",
        )

    scenario = {
        "id": key,
        "format": 2,
        "passScore": _int(f"{where}.passScore", lesson.get("passScore"), DEFAULT_PASS, 1, 100),
        "penaltyPoints": _int(
            f"{where}.outOfOrderPenalty", lesson.get("outOfOrderPenalty"), DEFAULT_PENALTY, 0, 100
        ),
        "steps": steps,
        "deductions": deductions,
        "maxDeductions": _int(f"{where}.maxMistakes", lesson.get("maxMistakes"), 0, 0, 50),
        "minDurationMs": 1000
        * _int(f"{where}.minSeconds", lesson.get("minSeconds"), 2 * len(steps), 0, 3600),
    }
    fault_text = {}
    if faults:
        scenario["faults"] = []
        for i, fault in enumerate(faults):
            fault_id = fault_ids[i]
            scenario["faults"].append(
                {
                    "id": fault_id,
                    "requires": [
                        s["id"] for s in steps if step_text[s["id"]].get("fault") == fault_id
                    ],
                    "weight": _int(f"{where}.faults[{i}].weight", fault.get("weight"), 1, 1, 100),
                }
            )
            fault_text[fault_id] = {
                "briefing": shown.text(
                    _str(f"{where}.faults[{i}].briefing", fault.get("briefing"), limit=600),
                    locale,
                )
            }
    presentation = {
        "player": shown.PLAYER_CONTRACT,
        "kind": "procedure",
        "defaultLocale": locale,
        "title": shown.text(lesson["title"], locale),
        **({"briefing": shown.text(lesson["briefing"], locale)} if lesson.get("briefing") else {}),
        "steps": step_text,
        "deductions": deduction_text,
        "faults": fault_text,
    }
    return scenario, presentation


def _items(where: str, lesson: dict) -> list[dict]:
    items = lesson.get("questions")
    if not isinstance(items, list) or not 1 <= len(items) <= 50:
        raise PackError(where, "needs 1 to 50 questions.")
    checked = []
    for i, item in enumerate(items, 1):
        qw = f"{where}.questions[{i}]"
        wrong = item.get("wrong") if isinstance(item, dict) else None
        if not isinstance(wrong, list) or not 1 <= len(wrong) <= 5:
            raise PackError(qw, "needs a prompt, an answer and 1 to 5 wrong options.")
        checked.append(
            {
                "prompt": _str(f"{qw}.prompt", item.get("prompt"), limit=600),
                "answer": _str(f"{qw}.answer", item.get("answer"), limit=300),
                "wrong": [_str(f"{qw}.wrong", w, limit=300) for w in wrong],
                "why": _str(f"{qw}.why", item.get("why"), limit=800),
                "cite": _str(f"{qw}.cite", item.get("cite"), required=False, limit=120),
                # Optional, for learners who read little: a photo of what the question
                # is about and a recorded Coach Ray clip reading it. The quiz checks
                # (parse_questions) hold them to uploaded files or https links.
                **({"image": item["image"]} if isinstance(item.get("image"), dict) else {}),
                **({"audio": item["audio"]} if isinstance(item.get("audio"), str) else {}),
            }
        )
    return checked


def _arcade_quiz(where: str, key: str, lesson: dict, locale: str) -> tuple[dict, dict]:
    """Quiz items as a format 2 scenario: each question a step, each wrong option a
    deduction. The answer key reaches the client, so arcade quizzes are never ranked."""
    items = _items(where, lesson)
    cost = max(1, (100 + len(items) - 1) // len(items))
    steps, deductions, step_text, deduction_text, questions = [], [], {}, {}, []
    for n, item in enumerate(items, 1):
        step_id = f"q{n:02d}"
        steps.append(
            {
                "id": step_id,
                "points": 0,
                "required": True,
                "after": [f"q{n - 1:02d}"] if n > 1 else [],
            }
        )
        why = item["why"] + (f" [{item['cite']}]" if item["cite"] else "")
        step_text[step_id] = {
            "label": shown.text(item["answer"], locale),
            "why": shown.text(why, locale),
        }
        questions.append(
            {
                "step": step_id,
                "prompt": shown.text(item["prompt"], locale),
                "why": shown.text(why, locale),
            }
        )
        for k, wrong in enumerate(item["wrong"]):
            wrong_id = f"{step_id}-{OPTION_IDS[k]}"
            deductions.append({"id": wrong_id, "points": cost, "critical": False})
            deduction_text[wrong_id] = {
                "label": shown.text(wrong, locale),
                "feedback": shown.text(why, locale),
                "question": step_id,
            }
    scenario = {
        "id": key,
        "format": 2,
        "passScore": _int(f"{where}.passScore", lesson.get("passScore"), DEFAULT_PASS, 1, 100),
        "penaltyPoints": 0,
        "steps": steps,
        "deductions": deductions,
        "minDurationMs": 1500 * len(steps),
    }
    presentation = {
        "player": shown.PLAYER_CONTRACT,
        "kind": "quiz",
        "defaultLocale": locale,
        "title": shown.text(lesson["title"], locale),
        **({"briefing": shown.text(lesson["briefing"], locale)} if lesson.get("briefing") else {}),
        "steps": step_text,
        "deductions": deduction_text,
        "faults": {},
        "questions": questions,
    }
    return scenario, presentation


def _quiz(where: str, lesson: dict) -> dict:
    """Quiz items as a platform quiz: graded on the server, keys never sent to learners."""
    questions = []
    for n, item in enumerate(_items(where, lesson), 1):
        # The answer's position is fixed per question (not always first), so a learner
        # can't learn "always pick a".
        options = list(item["wrong"])
        position = n % (len(options) + 1)
        options.insert(position, item["answer"])
        why = item["why"] + (f" [{item['cite']}]" if item["cite"] else "")
        questions.append(
            {
                "id": f"q{n:02d}",
                "type": "mcq",
                "prompt": item["prompt"],
                "points": 1,
                "options": [
                    {
                        "id": OPTION_IDS[k],
                        "text": text,
                        **({"isCorrect": True} if k == position else {}),
                    }
                    for k, text in enumerate(options)
                ],
                "answerKey": [],
                "feedback": {"correct": why, "incorrect": why},
                **{k: item[k] for k in ("image", "audio") if k in item},
            }
        )
    try:
        parse_questions(questions)
    except MalformedQuiz as err:
        raise PackError(where, "the questions don't make a valid quiz.") from err
    return {
        "title": lesson["title"],
        "questions": questions,
        "passThreshold": _int(f"{where}.passScore", lesson.get("passScore"), DEFAULT_PASS, 1, 100),
        "maxAttempts": _int(f"{where}.maxAttempts", lesson.get("maxAttempts"), 0, 0, 20) or None,
    }


def _hash(item: CompiledLesson) -> str:
    return digest({k: v for k, v in item.__dict__.items() if k not in ("hash", "order")})


def _text_version(where: str, sim_lesson: CompiledLesson, lesson: dict, locale: str):
    """The same objective without the simulator, as a server-graded quiz: put the steps in
    order, pick out the unsafe actions, and say what to do in each condition a run can
    start in. Completing it counts for the simulator lesson (`Lesson.alternative_for`)."""

    def say(value) -> str:
        return value.get(locale, "") if isinstance(value, dict) else str(value)

    shown_steps = sim_lesson.presentation["steps"]
    shown_hazards = sim_lesson.presentation["deductions"]
    always = [s["id"] for s in sim_lesson.scenario["steps"] if s["required"]]
    hazards = [d["id"] for d in sim_lesson.scenario["deductions"]]
    questions = [
        {
            "id": "q01",
            "type": "ordering",
            "prompt": "Put these steps in the order you would carry them out.",
            "points": 2,
            "options": [
                {"id": f"s{i}", "text": say(shown_steps[sid]["label"])}
                for i, sid in enumerate(always)
            ],
            "answerKey": [f"s{i}" for i in range(len(always))],
            "feedback": {
                "correct": "That's the order.",
                "incorrect": "The order is: "
                + "; ".join(say(shown_steps[sid]["label"]) for sid in always)
                + ".",
            },
        },
        {
            "id": "q02",
            "type": "multi_select",
            "prompt": "Which of these are unsafe? Select all that apply.",
            "points": 2,
            "options": [
                *(
                    {"id": f"h{i}", "text": say(shown_hazards[h]["label"]), "isCorrect": True}
                    for i, h in enumerate(hazards)
                ),
                *(
                    {"id": f"s{i}", "text": say(shown_steps[sid]["label"])}
                    for i, sid in enumerate(always[:2])
                ),
            ],
            "answerKey": [],
            "feedback": {
                "correct": "Right: each of those is unsafe.",
                "incorrect": " ".join(say(shown_hazards[h]["feedback"]) for h in hazards),
            },
        },
    ]
    for n, fault in enumerate(sim_lesson.scenario.get("faults", []), start=3):
        if not fault["requires"]:
            continue
        right = fault["requires"][0]
        wrong = hazards[:3]
        options = [
            {"id": f"h{i}", "text": say(shown_hazards[h]["label"])} for i, h in enumerate(wrong)
        ]
        options.insert(
            n % (len(options) + 1),
            {"id": "a", "text": say(shown_steps[right]["label"]), "isCorrect": True},
        )
        why = say(shown_steps[right].get("why", {})) or say(shown_steps[right]["label"])
        briefing = say(sim_lesson.presentation["faults"][fault["id"]]["briefing"])
        questions.append(
            {
                "id": f"q{n:02d}",
                "type": "mcq",
                "prompt": f"{briefing} What do you do?",
                "points": 1,
                "options": options,
                "answerKey": [],
                "feedback": {"correct": why, "incorrect": why},
            }
        )
    try:
        parse_questions(questions)
    except MalformedQuiz as err:
        raise PackError(where, "its text version doesn't make a valid quiz.") from err
    item = CompiledLesson(
        key=f"{sim_lesson.key}-text",
        slug=f"{sim_lesson.slug}-text",
        kind="quiz",
        title=f"{sim_lesson.title} (text version)",
        order=sim_lesson.order + 1,
        minutes=sim_lesson.minutes,
        xp=sim_lesson.xp,
        framework_tags=sim_lesson.framework_tags,
        key_points=sim_lesson.key_points,
        ranked=False,
        quiz={
            "title": f"{sim_lesson.title} (text version)",
            "questions": questions,
            "passThreshold": _int(
                f"{where}.passScore", lesson.get("passScore"), DEFAULT_PASS, 1, 100
            ),
            "maxAttempts": None,
        },
        alternative_of=sim_lesson.key,
    )
    item.hash = _hash(item)
    return item


def compile_pack(pack: dict) -> CompiledPack:
    """Check a pack and compile it. Raises `PackError` (a 400) on the first problem."""
    if not isinstance(pack, dict):
        raise PackError("pack", "must be a JSON object.")
    if pack.get("format") != PACK_FORMAT:
        raise PackError("format", f"must be {PACK_FORMAT}.")
    slug = _slug("pack", pack.get("pack"))
    category = pack.get("category")
    if category not in CATEGORIES:
        raise PackError("category", f"must be one of {', '.join(CATEGORIES)}.")
    locale = _str("locale", pack.get("locale", "en"), limit=10)
    review = pack.get("review") or {"status": "draft"}
    if not isinstance(review, dict):
        raise PackError("review", "must be an object.")
    disclaimer = _str("disclaimer", pack.get("disclaimer", DISCLAIMER), limit=1000)
    compiled = CompiledPack(
        slug=slug,
        version=_str("version", pack.get("version"), limit=40),
        title=_str("title", pack.get("title")),
        category=category,
        locale=locale,
        approved=review_approved(review),
        review=review,
    )
    lesson_keys: set[str] = set()
    courses = pack.get("courses")
    if not isinstance(courses, list) or not courses:
        raise PackError("courses", "needs at least one course.")
    for ci, course in enumerate(courses):
        cw = f"courses[{ci}]"
        course_slug = _slug(f"{cw}.slug", course.get("slug"))
        c = CompiledCourse(
            key=f"{slug}/{course_slug}",
            title=_str(f"{cw}.title", course.get("title")),
            description=(
                _str(f"{cw}.description", course.get("description"), limit=4000)
                + "\n\n"
                + disclaimer
            ).strip(),
            tags=sorted({category, *[str(t) for t in course.get("tags", [])]}),
        )
        for mi, module in enumerate(course.get("modules") or []):
            mw = f"{cw}.modules[{mi}]"
            module_slug = _slug(f"{mw}.slug", module.get("slug"))
            m = CompiledModule(
                key=f"{c.key}/{module_slug}",
                title=_str(f"{mw}.title", module.get("title")),
                label=_str(f"{mw}.label", module.get("label"), required=False, limit=100),
                order=mi,
            )
            for li, lesson in enumerate(module.get("lessons") or []):
                lw = f"{mw}.lessons[{li}]"
                lesson_slug = _slug(f"{lw}.slug", lesson.get("slug"))
                key = f"{slug}/{lesson_slug}"
                if key in lesson_keys:
                    raise PackError(lw, f"lesson slug {lesson_slug!r} is used twice in the pack.")
                lesson_keys.add(key)
                kind = lesson.get("kind")
                if kind not in LESSON_KINDS:
                    raise PackError(lw, f"kind must be one of {', '.join(LESSON_KINDS)}.")
                _str(f"{lw}.title", lesson.get("title"))
                cites = [_str(f"{lw}.cite", x, limit=120) for x in lesson.get("cite", [])]
                if kind != "arcade-quiz" and not cites:
                    raise PackError(
                        lw,
                        "cite the standard this lesson teaches (e.g. "
                        "`29 CFR 1926.502(d)`), so a reviewer can check it.",
                    )
                item = CompiledLesson(
                    key=key,
                    slug=lesson_slug,
                    kind=kind,
                    title=lesson["title"].strip(),
                    order=li,
                    minutes=_int(f"{lw}.minutes", lesson.get("minutes"), 0, 0, 240) or None,
                    xp=_int(f"{lw}.xp", lesson.get("xp"), 30, 0, 500),
                    framework_tags=cites,
                    key_points=_key_points(lw, lesson, cites),
                    # Ranked only when it is a simulator run and the content is signed off.
                    ranked=kind == "procedure"
                    and compiled.approved
                    and (lesson.get("arcade") or {}).get("ranked", True),
                )
                if kind == "procedure":
                    item.scenario, item.presentation = _procedure(lw, key, lesson, locale)
                elif kind == "arcade-quiz":
                    item.scenario, item.presentation = _arcade_quiz(lw, key, lesson, locale)
                else:
                    item.quiz = _quiz(lw, lesson)
                if item.scenario is not None:
                    try:
                        sim.validate_scenario(item.scenario)
                    except ValidationError as err:
                        raise PackError(
                            lw, f"forge-sim rejects the scenario: {err.detail}"
                        ) from err
                    shown.validate(item.presentation, item.scenario)
                item.hash = _hash(item)
                m.lessons.append(item)
                if kind == "procedure" and lesson.get("alternative", True):
                    text_key = f"{key}-text"
                    if text_key in lesson_keys:
                        raise PackError(lw, f"{lesson_slug}-text is reserved for its text version.")
                    lesson_keys.add(text_key)
                    m.lessons.append(_text_version(lw, item, lesson, locale))
            for order, item in enumerate(m.lessons):
                item.order = order
            if not m.lessons:
                raise PackError(mw, "needs at least one lesson.")
            c.modules.append(m)
        if not c.modules:
            raise PackError(cw, "needs at least one module.")
        compiled.courses.append(c)
    return compiled


# --- importing ---------------------------------------------------------------------
@dataclass
class ImportReport:
    pack: str
    version: str
    dry_run: bool
    published: bool
    approved: bool
    changes: list = field(default_factory=list)  # {"kind","key","action"}
    orphaned: list = field(default_factory=list)  # lesson keys no longer in the pack

    def note(self, kind: str, key: str, action: str) -> None:
        self.changes.append({"kind": kind, "key": key, "action": action})

    def as_json(self) -> dict:
        counts: dict[str, int] = {}
        for change in self.changes:
            counts[change["action"]] = counts.get(change["action"], 0) + 1
        return {
            "pack": self.pack,
            "version": self.version,
            "dryRun": self.dry_run,
            "published": self.published,
            "approved": self.approved,
            "counts": counts,
            "changes": self.changes,
            "orphaned": self.orphaned,
        }


class _DryRun(Exception):
    pass


def _upsert(model, report, kind, lookup: dict, values: dict):
    obj = model.objects.filter(**lookup).first()
    if obj is None:
        obj = model.objects.create(**lookup, **values)
        report.note(kind, lookup["content_key"], "created")
        return obj
    changed = [name for name, value in values.items() if getattr(obj, name) != value]
    if changed:
        for name in changed:
            setattr(obj, name, values[name])
        obj.save(update_fields=[*changed, "updated_at"])
        report.note(kind, lookup["content_key"], "updated")
    else:
        report.note(kind, lookup["content_key"], "unchanged")
    return obj


def import_pack(
    pack: dict,
    *,
    tenant,
    au_url: str,
    actor=None,
    publish=False,
    dry_run=False,
    changelog: list | None = None,
) -> ImportReport:
    """Upsert a pack into `tenant` (the library). Call with RLS bypassed or scoped to it.

    `changelog` is the pack's parsed `<pack>.CHANGELOG.md` (versioning.pack_version), put
    on every course of the pack so the admin app can show what changed. None leaves the
    courses' changelogs as they are (a pack uploaded in the app has no changelog file).

    Courses keep their status unless `publish` is set, which needs an approved review.
    With `dry_run` everything is computed and rolled back, so the report is the diff.
    """
    from apps.arcade import registry  # the arcade registers every simulator lesson
    from apps.standards.models import Scenario

    compiled = compile_pack(pack)
    if publish and not compiled.approved:
        raise PackError(
            "review",
            "a pack is published only after a qualified reviewer signs "
            "it off (status approved, reviewer, credential, reviewedOn).",
        )
    needs_player = any(lesson.scenario for lesson in compiled.lessons())
    if needs_player and not (
        isinstance(au_url, str) and au_url.startswith(("https://", "http://"))
    ):
        raise PackError("auUrl", "simulator lessons need the player's absolute URL.")
    report = ImportReport(compiled.slug, compiled.version, dry_run, publish, compiled.approved)
    try:
        with transaction.atomic():
            for course in compiled.courses:
                course_values = {
                    "title": course.title,
                    "description": course.description,
                    "tags": course.tags,
                    "content_version": compiled.version,
                }
                if changelog is not None:
                    course_values["changelog"] = changelog
                if publish:
                    course_values["status"] = PublishStatus.PUBLISHED
                c = _upsert(
                    Course,
                    report,
                    "course",
                    {"tenant": tenant, "content_key": course.key},
                    course_values,
                )
                if c.created_by_id is None and actor is not None:
                    c.created_by = actor
                    c.save(update_fields=["created_by"])
                for module in course.modules:
                    m = _upsert(
                        Module,
                        report,
                        "module",
                        {"tenant": tenant, "course": c, "content_key": module.key},
                        {"title": module.title, "label": module.label, "order": module.order},
                    )
                    for lesson in module.lessons:
                        _import_lesson(
                            lesson,
                            module=m,
                            tenant=tenant,
                            au_url=au_url,
                            actor=actor,
                            report=report,
                            scenario_model=Scenario,
                        )
                        if lesson.scenario is not None:
                            registry.register(
                                key=lesson.key,
                                title=lesson.title,
                                category=compiled.category,
                                kind=lesson.presentation["kind"],
                                ranked=lesson.ranked,
                                scenario=lesson.scenario,
                                pack=compiled.slug,
                                version=compiled.version,
                            )
                by_key = {
                    lsn.content_key: lsn
                    for lsn in Lesson.objects.filter(tenant=tenant, module__course=c)
                }
                for m_ in course.modules:
                    for ls in m_.lessons:
                        target = by_key.get(ls.alternative_of) if ls.alternative_of else None
                        row = by_key[ls.key]
                        if row.alternative_for_id != (target.pk if target else None):
                            row.alternative_for = target
                            row.save(update_fields=["alternative_for", "updated_at"])
                in_pack = {ls.key for m in course.modules for ls in m.lessons}
                report.orphaned += sorted(
                    set(
                        Lesson.objects.filter(tenant=tenant, module__course=c)
                        .exclude(content_key="")
                        .values_list("content_key", flat=True)
                    )
                    - in_pack
                )
            if dry_run:
                raise _DryRun()
    except _DryRun:
        pass
    return report


def _import_lesson(
    lesson: CompiledLesson, *, module, tenant, au_url, actor, report, scenario_model
) -> None:
    values = {
        "module": module,
        "title": lesson.title,
        "order": lesson.order,
        "estimated_minutes": lesson.minutes,
        "xp_reward": lesson.xp,
        "framework_tags": lesson.framework_tags,
        "key_points": lesson.key_points,
        "content_hash": lesson.hash,
    }
    if lesson.scenario is not None:
        separator = "&" if "?" in au_url else "?"
        values |= {
            "content_type": "unity",
            "external_url": f"{au_url}{separator}content={lesson.key}",
            "asset_ref": "",
            "quiz": None,
        }
    else:
        existing = Lesson.objects.filter(
            tenant=tenant, content_key=lesson.key, module__course=module.course
        ).select_related("quiz")
        quiz = existing.first().quiz if existing.exists() else None
        quiz_values = {
            "title": lesson.quiz["title"],
            "questions": lesson.quiz["questions"],
            "pass_threshold": lesson.quiz["passThreshold"],
            "max_attempts": lesson.quiz["maxAttempts"],
        }
        if quiz is None:
            quiz = Quiz.objects.create(tenant=tenant, created_by=actor, **quiz_values)
        else:
            for name, value in quiz_values.items():
                setattr(quiz, name, value)
            quiz.save()
        values |= {"content_type": "quiz", "external_url": "", "asset_ref": "", "quiz": quiz}
    # Lessons are matched within the course, so a lesson can move between modules.
    obj = Lesson.objects.filter(
        tenant=tenant, content_key=lesson.key, module__course=module.course
    ).first()
    if obj is None:
        obj = Lesson.objects.create(tenant=tenant, content_key=lesson.key, **values)
        report.note("lesson", lesson.key, "created")
    elif obj.content_hash != lesson.hash or obj.module_id != module.pk or obj.order != lesson.order:
        for name, value in values.items():
            setattr(obj, name, value)
        obj.save()
        report.note("lesson", lesson.key, "updated")
    else:
        report.note("lesson", lesson.key, "unchanged")
    if lesson.scenario is not None:
        scenario_model.objects.update_or_create(
            lesson=obj,
            defaults={
                "tenant": tenant,
                "data": lesson.scenario,
                "presentation": lesson.presentation,
                "updated_by": actor,
            },
        )
    else:
        scenario_model.objects.filter(lesson=obj).delete()
