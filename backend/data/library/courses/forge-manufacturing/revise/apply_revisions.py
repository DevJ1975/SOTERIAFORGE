"""Apply the Wave A revisions to the Forge Manufacturing lessons.

    python backend/data/library/courses/forge-manufacturing/revise/apply_revisions.py [topic ...]

Why this exists: the 2026-12-17 format review (Claude Doc "Forge Manufacturing: course
format and design review") found the lessons were sound on content but weak on format
and assessment: the longest answer was usually the right one, right and wrong answers
got the same feedback, nothing was marked critical, the lesson check was five fixed
questions, slides carried CFR citations a slow reader has to wade through, and the
listed minutes were far above what the lessons actually take.

The lessons were first written by per-lesson builder scripts (project files
forge-manufacturing/wave1/). Rather than edit fourteen of those, each lesson's changes
are written down in `<topic>.json` beside this script and applied here, so a re-run
gives the same result. Every step checks before it changes anything, so running it
twice is harmless.

What one `<topic>.json` can hold (all optional):

    objectives   [{tag, text}]       the lesson's objectives, written for the record
    goals        [str]               the same goals in plain words, for the new slide
    goalsSay     str                 Coach Ray's narration for that slide
    notes        {slideId: str}      trainer notes (added to any notes already there)
    site         {slideId: str}      an "At your site" bullet ({{site.*}} tokens welcome)
    fix          {itemId: {...}}     edits to a quiz or exam-bank item: prompt, options
                                     {optionId: text}, correct, incorrect
    critical     [itemId]            items a learner must get right to pass
    addQuiz      [item]              new lesson-check items
    addBank      [item]              new exam-bank items (they feed the final exam)
    quizDraw     int                 how many lesson-check items one attempt asks (8)

After running it, bump each changed lesson with scripts/content/version.py and rebuild
the final exam with build_final_exam.py.
"""

import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COURSE = HERE.parent
MANIFEST = json.loads((COURSE / "manifest.json").read_text(encoding="utf-8"))
LIBRARY = COURSE.parent.parent / MANIFEST["library"]
VOICE = "eleven:1S5D8qkOhodSWhgvRavU"

# A callout that is only a citation ("29 CFR 1910.36(b)", "OSH Act Section 11(c). ...")
# moves to the trainer notes. Learners still hear the rule in the narration and see
# the citation in the question feedback; on the slide it was reading load.
CITATION = re.compile(r"^(29 CFR|40 CFR|OSH Act|ANSI|NFPA|\d{4}\.\d+)", re.I)

# Speaking rate used to estimate minutes: Coach Ray reads at about 140 words a minute,
# and a learner spends a little time on each slide's picture and bullets.
WORDS_PER_MINUTE = 140
SECONDS_PER_SLIDE = 15


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def add_note(slide: dict, text: str) -> None:
    notes = slide.get("notes") or ""
    if text in notes:
        return
    slide["notes"] = f"{notes}\n\n{text}".strip() if notes else text


def deck_minutes(slides: list[dict]) -> int:
    words = sum(len(s.get("narration", {}).get("script", "").split()) for s in slides)
    seconds = words / WORDS_PER_MINUTE * 60 + SECONDS_PER_SLIDE * len(slides)
    return max(2, math.ceil(seconds / 60))


def revise(topic: str) -> list[str]:
    folder = LIBRARY / topic
    rev_path = HERE / f"{topic}.json"
    if not rev_path.is_file():
        return [f"{topic}: no revision file, skipped"]
    rev = load(rev_path)
    course = load(folder / "course.json")
    bank = load(folder / "exam-bank.json")
    report = []

    if "objectives" in rev:
        course["objectives"] = rev["objectives"]
    # A course certificate lasts a year; the training matrix reopens it then. Employers
    # can change it per course. Kept if the file already sets its own value.
    course.setdefault("validForMonths", 12)

    decks = course["decks"]
    first = next(iter(decks))
    if rev.get("goals") and not any(s["id"] == "goals" for s in decks[first]):
        decks[first].insert(
            1,
            {
                "id": "goals",
                "title": "What you'll be able to do",
                "layout": "title",
                "transition": "fade",
                "blocks": [{"type": "bullets", "id": "goals-b", "items": rev["goals"]}],
                "narration": {"script": rev["goalsSay"], "voice": VOICE},
                "notes": (
                    "The lesson's goals in plain words. In a class, ask who has done "
                    "this job and what went wrong; start from their answers."
                ),
            },
        )
        report.append("goals slide")

    moved = 0
    for slides in decks.values():
        for slide in slides:
            keep = []
            for block in slide["blocks"]:
                if block["type"] == "callout" and CITATION.match(block.get("text", "")):
                    add_note(slide, f"Source: {block['text']}")
                    moved += 1
                else:
                    keep.append(block)
            slide["blocks"] = keep
            if rev.get("notes", {}).get(slide["id"]):
                add_note(slide, rev["notes"][slide["id"]])
            site = rev.get("site", {}).get(slide["id"])
            if site and not isinstance(site, str):
                # One "At your site" line per slide, as plain text: a list here would
                # land inside the bullets as a nested list and the deck would not load.
                raise SystemExit(f"{topic}: site line for {slide['id']} must be one string")
            if site:
                bullets = next((b for b in slide["blocks"] if b["type"] == "bullets"), None)
                if bullets is None:
                    bullets = {"type": "bullets", "id": f"{slide['id']}-b", "items": []}
                    slide["blocks"].append(bullets)
                if site not in bullets["items"]:
                    bullets["items"].append(site)
    if moved:
        report.append(f"{moved} citation callouts to notes")

    quiz = course["quiz"]
    items = {q["id"]: q for q in quiz["questions"]} | {i["id"]: i for i in bank["items"]}
    for item_id, change in rev.get("fix", {}).items():
        item = items[item_id]
        if "prompt" in change:
            item["prompt"] = change["prompt"]
        for option_id, text in change.get("options", {}).items():
            next(o for o in item["options"] if o["id"] == option_id)["text"] = text
        for key in ("correct", "incorrect"):
            if key in change:
                item.setdefault("feedback", {})[key] = change[key]
    have = {q["id"] for q in quiz["questions"]}
    quiz["questions"] += [q for q in rev.get("addQuiz", []) if q["id"] not in have]
    have = {i["id"] for i in bank["items"]}
    bank["items"] += [i for i in rev.get("addBank", []) if i["id"] not in have]
    items |= {q["id"]: q for q in quiz["questions"] + bank["items"]}
    for item_id in rev.get("critical", []):
        items[item_id]["critical"] = True
    quiz["drawCount"] = rev.get("quizDraw", 8)

    for module in course["modules"]:
        for lesson in module["lessons"]:
            if lesson["type"] == "slides":
                lesson["minutes"] = deck_minutes(decks[lesson["deck"]])
            elif lesson["type"] == "quiz":
                lesson["minutes"] = 5

    report += check(topic, course, bank)
    save(folder / "course.json", course)
    save(folder / "exam-bank.json", bank)
    return report


def check(topic: str, course: dict, bank: dict) -> list[str]:
    """The rules the review set. A broken rule stops the run, so nothing half-fixed ships."""
    problems, longest, mcqs, which = [], 0, 0, []
    for item in course["quiz"]["questions"] + bank["items"]:
        feedback = item.get("feedback", {})
        if feedback.get("correct") == feedback.get("incorrect"):
            problems.append(f"{item['id']}: right and wrong feedback are the same")
        if item["type"] == "mcq":
            right = [o for o in item["options"] if o.get("isCorrect")]
            if len(right) != 1:
                problems.append(f"{item['id']}: needs exactly one right answer")
                continue
            mcqs += 1
            if max(len(o["text"]) for o in item["options"]) == len(right[0]["text"]):
                longest += 1
                which.append(item["id"])
        image = item.get("image")
        if image and not image.get("alt"):
            problems.append(f"{item['id']}: picture has no alt text")
    # The other way round is a clue too: if the longest answer is almost never right,
    # learners learn to skip it. About one in four is what chance gives with four options.
    if mcqs >= 12 and longest / mcqs < 0.15:
        problems.append(f"right answer is the longest in only {longest} of {mcqs} questions")
    if mcqs and longest / mcqs > 0.35:
        problems.append(
            f"right answer is the longest in {longest} of {mcqs} questions: {', '.join(which)}"
        )
    if len(course["quiz"]["questions"]) < course["quiz"]["drawCount"]:
        problems.append("fewer lesson-check items than the draw")
    if problems:
        raise SystemExit(f"{topic}:\n  " + "\n  ".join(problems))
    crit = sum(1 for i in course["quiz"]["questions"] + bank["items"] if i.get("critical"))
    return [
        f"quiz {len(course['quiz']['questions'])} (draw {course['quiz']['drawCount']}), "
        f"bank {len(bank['items'])}, critical {crit}, longest-is-right {longest}/{mcqs}"
    ]


if __name__ == "__main__":
    for name in sys.argv[1:] or MANIFEST["lessons"]:
        print(f"{name}: " + "; ".join(revise(name)))
