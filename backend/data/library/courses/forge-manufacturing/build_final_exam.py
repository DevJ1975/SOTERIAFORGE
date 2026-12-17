"""Build final_exam/course.json from the 14 lesson exam banks.

    python backend/data/library/courses/forge-manufacturing/build_final_exam.py

Blueprint (2026-12-17 format review, Wave A): a bank of 70 items, five from each of the
14 lessons, and every attempt asks 25 of them (`drawCount`). Pass mark 80%.

- Within a lesson the five items rotate across its objectives, so every objective is in
  the bank before any gets a second item.
- Each lesson with life-safety items brings one of them in as `critical`. The quiz
  engine (apps/assessments/grading.py `draw`) always asks every critical item and a
  wrong answer on one fails the attempt, so we keep it to one per lesson (12 in all):
  more than that and the "25 drawn" would be mostly a fixed list.
- The rest of the draw rotates across objectives, so the item keeps its `objective`.
- The final never replays the lesson check: a bank item that asks the same question as
  one of its lesson's check items (see `replays_lesson_check`) stays out of the exam, so
  passing the final means more than remembering last week's answer.
- Bank pictures come along: `picture:<name>` becomes `picture:<lesson>.<name>`, with a
  `pictures` entry that points back into the lesson's own media folder (no copies).
  The seeder joins that path onto final_exam/media/, which is why the empty folder is
  kept in git (final_exam/media/.gitkeep).

The output is deterministic.
"""

import json
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
LIBRARY = HERE.parent.parent / MANIFEST["library"]
MANDATORY = MANIFEST["lessons"][:6]
ELECTIVE = MANIFEST["lessons"][6:]
PER_LESSON = 5
DRAW = 25
TITLE = "Forge Manufacturing · Final Exam"


def pick(items: list[dict], n: int) -> list[dict]:
    """n items from one lesson bank: its first critical item (if any) leads, then the
    rest rotate across the lesson's objectives. Other critical items are skipped so the
    exam carries exactly one per lesson."""
    first_critical = next((item for item in items if item.get("critical")), None)
    by_objective = defaultdict(list)
    out = [first_critical] if first_critical else []
    for item in items:
        if item.get("critical"):
            continue
        by_objective[item["objective"]].append(item)
    # Picture questions go first within each objective: many of our learners read
    # little, and a photo question tests the hazard rather than the reading.
    queues = [
        sorted(by_objective[key], key=lambda item: "image" not in item)
        for key in sorted(by_objective)
    ]
    while len(out) < n:
        progressed = False
        for queue in queues:
            if queue and len(out) < n:
                out.append(queue.pop(0))
                progressed = True
        if not progressed:
            raise SystemExit(f"Not enough bank items ({len(out)} of {n}).")
    return out


def current_version() -> str:
    """The version in the exam file as it stands (0.1.0 for a first build)."""
    path = HERE / "final_exam" / "course.json"
    if not path.is_file():
        return "0.1.0"
    return json.loads(path.read_text(encoding="utf-8")).get("version", "0.1.0")


def _alike(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def _key_text(question: dict) -> str:
    return next((o["text"] for o in question.get("options", []) if o.get("isCorrect")), "")


def replays_lesson_check(item: dict, check: list[dict]) -> bool:
    """True when a bank item is the lesson check's question again.

    Wording alone misleads: picture questions all read "What is this worker doing?",
    so a near-identical prompt only counts when the right answers match too. A prompt
    that is almost word for word the same (90%+) counts on its own.
    """
    for question in check:
        prompt = _alike(question["prompt"], item["prompt"])
        if prompt >= 0.9 or (prompt >= 0.7 and _alike(_key_text(question), _key_text(item)) >= 0.5):
            return True
    return False


def lesson_check(name: str) -> list[dict]:
    course = json.loads((LIBRARY / name / "course.json").read_text(encoding="utf-8"))
    return course["quiz"]["questions"]


def lesson_pictures(name: str) -> dict:
    course = json.loads((LIBRARY / name / "course.json").read_text(encoding="utf-8"))
    return course.get("pictures", {})


def build() -> dict:
    questions, objectives, pictures = [], [], {}
    for name in MANDATORY + ELECTIVE:
        bank = json.loads((LIBRARY / name / "exam-bank.json").read_text(encoding="utf-8"))
        known = lesson_pictures(name)
        check = lesson_check(name)
        fresh = [item for item in bank["items"] if not replays_lesson_check(item, check)]
        for item in pick(fresh, PER_LESSON):
            objectives.append(item["objective"])
            question = json.loads(json.dumps(item))
            image = question.get("image")
            if isinstance(image, dict) and str(image.get("src", "")).startswith("picture:"):
                key = image["src"].removeprefix("picture:")
                if key in known:
                    # Relative to final_exam/media/: up to the library, then into the
                    # lesson's media folder.
                    pictures[f"{name}.{key}"] = {
                        "file": f"../../../../{MANIFEST['library']}/{name}/media/"
                        + known[key]["file"]
                    }
                    image["src"] = f"picture:{name}.{key}"
                else:
                    question.pop("image")
            questions.append(question)
    assert len(questions) == PER_LESSON * len(MANIFEST["lessons"])
    # Spread the right answers evenly over a-d (the banks were balanced per lesson,
    # not per draw): move question i's right option to position i % 4.
    for i, question in enumerate(questions):
        options = question["options"]
        if len(options) != 4:
            continue
        right = next(j for j, option in enumerate(options) if option.get("isCorrect"))
        options[right], options[i % 4] = options[i % 4], options[right]
        for j, option in enumerate(options):
            option["id"] = "abcd"[j]
    return {
        "format": 1,
        "pack": "forge-manufacturing",
        # The exam's version is bumped by scripts/content/version.py (with a changelog
        # entry), not by this script, so a rebuild keeps whatever version is there now.
        "version": current_version(),
        "category": "general-industry",
        "assetPrefix": "forge-mfg-exam-",
        "title": TITLE,
        "description": (
            f"The Forge Manufacturing final exam: {DRAW} questions drawn from a bank of "
            f"{len(questions)} across all 14 lessons, with every life-safety question "
            "always asked. Pass mark 80%, and a wrong answer on a life-safety question "
            "means another try. Built from the lesson exam banks by build_final_exam.py."
        ),
        "summary": (
            f"{DRAW} questions across all 14 lessons. Score 80% or better, and get every "
            "life-safety question right, to pass."
        ),
        "tags": ["GI", "final-exam"],
        "review": {
            "status": "draft",
            "reviewer": "",
            "credential": "",
            "reviewedOn": "",
            "notes": (
                "Drawn from the lesson exam banks, which are drafts for Jay's technical review."
            ),
        },
        "objectives": objectives,
        "pictures": pictures,
        "videos": {},
        "decks": {},
        "games": {},
        "quiz": {
            "title": TITLE,
            "passThreshold": 80,
            "drawCount": DRAW,
            "questions": questions,
        },
        "modules": [
            {
                "title": "Final exam",
                "lessons": [
                    {
                        "type": "quiz",
                        "title": TITLE,
                        "minutes": 25,
                        "tags": ["GI"],
                        "xp": 200,
                    }
                ],
            }
        ],
    }


if __name__ == "__main__":
    out = HERE / "final_exam" / "course.json"
    out.write_text(json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out}")
