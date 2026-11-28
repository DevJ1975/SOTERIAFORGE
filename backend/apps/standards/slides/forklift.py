"""Forklift Operator: Classroom (Warehouse). The simulator's course text, set for a live class.

The source is the simulator's `course.json` (modules 1-10 are the warehouse) and
`forge-course.json` (the knowledge quiz). The simulator is not used in this course, so
`CLASSROOM` rewrites the lines that only make sense inside it: the "strike" becomes the real
consequence, the debrief becomes discussion prompts, and the few teach points that name the
simulator are reworded. OSHA citations are never changed.
"""

import json
import math
import re
import struct
from pathlib import Path

COURSE_TITLE = "Forklift Operator: Classroom (Warehouse)"
QUIZ_TITLE = "Forklift classroom knowledge quiz"
MODULES = range(1, 11)
MAX_IMAGE_WIDTH = 1600

# The repo copy of the sources (JSON + images optimized to 1600 px JPEG), so the command
# runs where the simulator's folders are not available (the API container).
DATA_DIR = Path(__file__).resolve().parents[3] / "data" / "forklift_classroom"

DOES_NOT_CERTIFY = (
    "This course does not by itself certify an operator. Your employer trains you on the "
    "truck you will drive and evaluates you in the workplace before certifying you "
    "(29 CFR 1910.178(l))."
)
# The simulator's quiz also covers the yard and rail modules (skill "08"), which this
# warehouse course does not teach. Those questions are left out; the pass mark keeps the
# source's percentage (24/30 = 80%), so the warehouse quiz is 25 questions, pass 20/25.
EXCLUDED_SKILLS = {"08"}


def course_description(total: int, passing: int) -> str:
    return (
        "Instructor-led forklift operator training for warehouse work: ten classroom modules "
        "taught live online, each with slides, discussion and a task to do on your own truck, "
        f"then the knowledge quiz ({total} questions, pass mark {passing}/{total}). The "
        "practical training and evaluation are done on site, on the truck, with your trainer. "
        + DOES_NOT_CERTIFY
    )


# Per module: `hazard` (the consequence, replacing the simulator's strike), `discuss`
# (live-class prompts), `tips` (trainer notes), `images` (image -> teach point index, 0-based)
# and any reworded fields.
CLASSROOM: dict[int, dict] = {
    1: {
        "hazard": "Travel with the forks raised and the truck is less stable, the load can "
        "fall and you cannot see the path. Strike racking and loads come down. Strike a "
        "person on foot and you can kill or maim them.",
        "discuss": [
            "Where should your forks be while you travel, and how would you check it on your "
            "truck?",
            "What do you do when a person steps into your aisle?",
            "Why is a raised load more dangerous while the truck is moving?",
        ],
        "tips": [
            "Have learners show the travel height with their hands: just clear of the floor, "
            "mast tilted back.",
            "Ask who has seen someone walk under raised forks. Make the rule personal.",
        ],
        "images": {"ang_side_low": 0, "ang_side_raised": 3},
    },
    2: {
        "teach": {
            3: "Check clearance before you move in: the beam height, the load height and "
            "anything overhead."
        },
        "captions": {"mkt_gauge": "Checking clearance at the rack"},
        "hazard": "A hard turn with a raised load can tip the truck over. Tip-overs are a "
        "leading cause of forklift deaths, and the operator is often the one crushed.",
        "discuss": [
            "At what exact moment do you start raising a load?",
            "What do you check at the rack before you move in?",
            "What happens to the truck's balance as the load goes up?",
        ],
        "tips": [
            "Draw the stability triangle and show the combined centre of gravity moving up "
            "and out as the load rises.",
            "Ask learners for their site's highest beam and their truck's capacity at that height.",
        ],
        "images": {"mkt_setdown": 0, "mkt_gauge": 3},
    },
    3: {
        "hazard": "Enter a crosswalk without slowing and sounding the horn and a person on "
        "foot can be struck. A struck pedestrian is often seriously hurt or killed.",
        "discuss": [
            "How early should you sound the horn before a crosswalk?",
            "Does the horn make it safe to keep going? Why not?",
            "Where are the blind corners on your own site?",
        ],
        "tips": [
            "Have learners sketch a crosswalk on their site and mark where they would slow "
            "and sound the horn.",
            "Stress that the horn only works if it is heard: earmuffs, noise, headphones.",
        ],
        "images": {"mkt_hero": 0, "ang_top": 2},
    },
    4: {
        "hazard": "Enter a trailer that is not secured or not in line and the truck can "
        "scrape the walls, break through a weak floor, or ride the trailer away from the "
        "dock, with you on it.",
        "discuss": [
            "What must be true about a trailer before a truck enters it?",
            "How do you line up before you cross into a trailer?",
            "Who checks the trailer floor at your site, and how?",
        ],
        "tips": [
            "Walk through your site's dock procedure step by step: restraint or chocks, "
            "dock plate, all-clear.",
            "Ask what a soft or broken trailer floor looks like and who they report it to.",
        ],
        "images": {"ang_trailer_square": 2},
    },
    5: {
        "teach": {
            2: "Hazards and people appear later in low light. Sound the horn at cross aisles "
            "and wherever your view is blocked."
        },
        "hazard": "In low light the same mistakes come with less warning. You see people "
        "and hazards later, so you have less distance to stop.",
        "discuss": [
            "What do you see later at night than in daylight?",
            "How should you change your speed in low light?",
            "Which areas of your site are poorly lit?",
        ],
        "tips": [
            "Ask learners to name one dark area on their site and who they would report it to.",
            "Link stopping distance to what you can see: if you cannot see it, you cannot "
            "stop for it.",
        ],
        "images": {"ang_night_inside": 0},
    },
    6: {
        "hazard": "Use a truck with a known or missed defect, such as a dead horn, a leaking "
        "hose or worn chains, and the defect fails when you need it most.",
        "discuss": [
            "Which checklist item is most often skipped, and why?",
            "What would you do on your site after tagging a truck out?",
            "Why is 'it still drives' not good enough?",
        ],
        "tips": [
            "Hand out your site's real checklist and walk it item by item.",
            "Show a tag-out tag and say who may remove it.",
        ],
        "images": {"mkt_inspection": 1},
    },
    7: {
        "real": "Read the data plate on the truck you will operate. A capacity quoted in "
        "class is not your truck's capacity.",
        "hazard": "Lift more than the plate allows, or a load whose weight sits too far out, "
        "and the truck can tip forward or drop the load. Speed and you cannot stop in the "
        "distance you can see.",
        "discuss": [
            "How do you find out a load's weight before you lift it?",
            "What would you do with an overweight load on your site?",
            "Where is the data plate on your truck, and what does it say?",
        ],
        "tips": [
            "Bring a photo of a real data plate and read it together: capacity, load centre, "
            "attachment.",
            "Ask for the posted speed limits on their site.",
        ],
        "images": {"ang_front34": 0},
    },
    8: {
        "hazard": "Drive forward blind with a tall load and you cannot see the person or "
        "obstacle in front of you until you hit it.",
        "discuss": [
            "What can you see from the seat with a tall load in front?",
            "What changes when you look back and travel in reverse?",
            "When would you ask for a spotter?",
        ],
        "tips": [
            "Have learners turn in their chairs to show how they look back while reversing.",
            "Agree the hand signals your site uses with a spotter.",
        ],
        "images": {"ang_blocked_cab": 0, "ang_rear34": 1},
    },
    9: {
        "teach": {
            0: "Do not enter a trailer until it is confirmed secured. At many sites a green "
            "dock light signals this; a light is a signal, not a guarantee."
        },
        "hazard": "Enter a trailer on a red light, or drive near an open dock edge, and the "
        "truck can go off the dock: a fall of several feet with the truck on top of you.",
        "discuss": [
            "What do you check before you enter a trailer?",
            "What does a green light mean at your site? Who controls it?",
            "How close is too close to a dock edge?",
        ],
        "tips": [
            "Ask who controls the dock lights and restraints at their site.",
            "Point out that an open dock door with no trailer looks like a doorway, not a drop.",
        ],
        "images": {"ang_dock_light": 0},
    },
    10: {
        "name": "Warehouse Review",
        "objective": "Bring every warehouse rule together before the practical on the truck.",
        "teach": {
            0: "This module reviews every warehouse rule together.",
            1: "This class does not certify an operator. The employer certifies after "
            "hands-on training and a workplace evaluation.",
            2: "On the job the rules come together: inspection, weighed loads, speed limits, "
            "horn use and high racking.",
        },
        "hazard": "Any earlier rule broken under time pressure brings its hazard back. "
        "Shortcuts pile up when the shift is busy.",
        "discuss": [
            "Which rule is hardest to keep up under time pressure?",
            "What do you do first at the start of a shift, and why?",
            "What still has to happen before you drive a real truck?",
        ],
        "tips": [
            "Run a quick round: each learner names one rule and the hazard it prevents.",
            "Explain the next steps: knowledge quiz, practical training on the truck, then "
            "the workplace evaluation.",
        ],
        "images": {"mkt_setdown": 3},
    },
}

# Quiz questions that name the simulator, reworded for the classroom (keys and cites kept).
QUIZ_REWORDS = {
    "You passed the simulator Skills Test. What does that mean?": {
        "q": "You passed this classroom course. What does that mean?",
        "why": "The classroom builds knowledge and judgment. Certification comes from the "
        "employer after practical training and an evaluation in the workplace.",
    }
}


class SourceError(ValueError):
    pass


def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as err:
        raise SourceError(f"Missing {path}.") from err
    except json.JSONDecodeError as err:
        raise SourceError(f"{path} is not valid JSON: {err}") from err


def load_modules(course: dict) -> list[dict]:
    """Modules 1-10 of `course.json`, in order."""
    modules = {m["n"]: m for m in course["modules"]}
    missing = [n for n in MODULES if n not in modules]
    if missing:
        raise SourceError(f"course.json is missing modules {missing}.")
    return [modules[n] for n in MODULES]


def load_quiz(source: Path) -> dict:
    """The warehouse quiz: yard and rail questions left out, the source's pass % kept.

    Returns `questions`, `passPct` (the source's passMark as a percentage) and
    `passCount` (the questions needed to reach it here).
    """
    quiz = read_json(source / "forge-course.json")["quiz"]
    source_total = len(quiz["questions"])
    if not source_total:
        raise SourceError("forge-course.json has no quiz questions.")
    pass_pct = round(quiz["passMark"] * 100 / source_total)
    questions = [
        {**q, **QUIZ_REWORDS.get(q["q"], {})}
        for q in quiz["questions"]
        if q.get("skill") not in EXCLUDED_SKILLS
    ]
    pass_count = math.ceil(pass_pct * len(questions) / 100)
    return {"questions": questions, "passPct": pass_pct, "passCount": pass_count}


def citations(osha: str) -> list[str]:
    """`29 CFR 1910.178(m)(1), (m)(2)` -> each citation in full, exactly as written."""
    match = re.match(r"^\s*(29 CFR )?(1910\.\d+)(.*)$", osha)
    if not match:
        return [osha.strip()]
    base = f"29 CFR {match.group(2)}"
    parts = [p.strip() for p in match.group(3).split(",") if p.strip()]
    return [f"{base}{p}" for p in parts] or [base]


def deck_spec(module: dict, next_title: str | None) -> dict:
    """One module as the slide deck generator's input (see `apps.standards.slides`)."""
    n = module["n"]
    extra = CLASSROOM[n]
    teach = list(module["teach"])
    for index, text in extra.get("teach", {}).items():
        teach[index] = text
    captions = extra.get("captions", {})
    images: dict[int, list[tuple[str, str]]] = {}
    for k, (name, caption) in enumerate(module["img"]):
        at = extra["images"].get(name, min(k, len(teach) - 1))
        images.setdefault(at, []).append((name, captions.get(name, caption)))
    return {
        "course": COURSE_TITLE,
        "n": n,
        "name": extra.get("name", module["name"]),
        "objective": extra.get("objective", module["objective"]),
        "osha": module["osha"],
        "teach": teach,
        "images": images,
        "hazard": extra["hazard"],
        "discuss": extra["discuss"],
        "real": extra.get("real", module["real"]),
        "tips": extra["tips"],
        "next": next_title,
        "closing": DOES_NOT_CERTIFY,
    }


def deck_specs(source: Path) -> list[dict]:
    """Every module's deck input, plus `minutes`: the class time (teach + debrief)."""
    course = read_json(source / "course.json")
    modules = load_modules(course)
    minutes = round(course.get("teachMin", 10) + course.get("debriefMin", 5))
    specs = []
    for i, module in enumerate(modules):
        if i + 1 < len(modules):
            following = modules[i + 1]
            name = CLASSROOM[following["n"]].get("name", following["name"])
            next_title = f"Module {following['n']:02d} · {name}"
        else:
            next_title = "The knowledge quiz"
        specs.append({**deck_spec(module, next_title), "minutes": minutes})
    return specs


def jpeg_size(raw: bytes) -> tuple[int, int] | None:
    """Width and height of a baseline or progressive JPEG, else None."""
    if raw[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 < len(raw):
        if raw[i] != 0xFF:
            return None
        marker = raw[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        (length,) = struct.unpack(">H", raw[i + 2 : i + 4])
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE):
            height, width = struct.unpack(">HH", raw[i + 5 : i + 9])
            return width, height
        i += 2 + length
    return None


def read_image(images: Path, name: str) -> bytes:
    """The image as a JPEG at most 1600 px wide.

    A JPEG that already fits is used as-is (the repo copy is pre-optimized). Anything else
    is converted with Pillow when it is installed; the backend does not depend on it.
    """
    jpg = images / f"{name}.jpg"
    if jpg.is_file():
        raw = jpg.read_bytes()
        size = jpeg_size(raw)
        if size and size[0] <= MAX_IMAGE_WIDTH:
            return raw
    source = jpg if jpg.is_file() else images / f"{name}.png"
    if not source.is_file():
        raise SourceError(f"Missing image {name}.jpg or .png in {images}.")
    try:
        from PIL import Image
    except ImportError as err:
        raise SourceError(
            f"{source.name} is not a JPEG of at most {MAX_IMAGE_WIDTH} px and Pillow is not "
            "installed to convert it. Use the repo copy (backend/data/forklift_classroom)."
        ) from err
    import io

    with Image.open(source) as image:
        image = image.convert("RGB")
        if image.width > MAX_IMAGE_WIDTH:
            height = round(image.height * MAX_IMAGE_WIDTH / image.width)
            image = image.resize((MAX_IMAGE_WIDTH, height), Image.LANCZOS)
        out = io.BytesIO()
        image.save(out, "JPEG", quality=80, optimize=True, progressive=True)
        return out.getvalue()
