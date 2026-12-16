"""Build final_exam/course.json from the 14 lesson exam banks.

    python backend/data/library/courses/forge-manufacturing/build_final_exam.py

Blueprint (Phase 2 Design pack): 50 items, 30 from the six mandatory lessons (5 each)
and 20 from the eight elective lessons (3 from the first four, 2 from the last four).
Within a lesson the items rotate across its objectives so every objective is covered
before any gets a second item. Pass mark 80%. The output is deterministic.
"""

import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
LIBRARY = HERE.parent.parent / MANIFEST["library"]
MANDATORY = MANIFEST["lessons"][:6]
ELECTIVE = MANIFEST["lessons"][6:]
COUNTS = {name: 5 for name in MANDATORY} | {
    name: (3 if i < 4 else 2) for i, name in enumerate(ELECTIVE)
}
TITLE = "Forge Manufacturing · Final Exam"


def pick(items: list[dict], n: int) -> list[dict]:
    by_objective = defaultdict(list)
    for item in items:
        by_objective[item["objective"]].append(item)
    queues = [by_objective[key] for key in sorted(by_objective)]
    out = []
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


def build() -> dict:
    questions, objectives = [], []
    for name in MANDATORY + ELECTIVE:
        bank = json.loads((LIBRARY / name / "exam-bank.json").read_text(encoding="utf-8"))
        for item in pick(bank["items"], COUNTS[name]):
            objectives.append(item["objective"])
            questions.append(
                json.loads(json.dumps({k: v for k, v in item.items() if k != "objective"}))
            )
    assert len(questions) == 50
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
            "The Forge Manufacturing final exam: 50 questions across all 14 lessons "
            "(30 from the six mandatory lessons, 20 from the eight electives). "
            "Pass mark 80%. Built from the lesson exam banks by build_final_exam.py."
        ),
        "summary": "50 questions across all 14 lessons. Score 80% or better to pass.",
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
        "pictures": {},
        "videos": {},
        "decks": {},
        "games": {},
        "quiz": {"title": TITLE, "passThreshold": 80, "questions": questions},
        "modules": [
            {
                "title": "Final exam",
                "lessons": [
                    {
                        "type": "quiz",
                        "title": TITLE,
                        "minutes": 45,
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
