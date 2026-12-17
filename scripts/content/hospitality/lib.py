"""Small helpers shared by the hospitality course builders.

They write the same course.json shape as the Forge Manufacturing and Heat builders
(slides, photo games, a drawn final check), so the existing loader
(`seed_forge_manufacturing --source <folder>`) loads these courses unchanged.
"""

import json
import random
import subprocess
from pathlib import Path

# Coach Ray: ElevenLabs "Nick - Warm, Smooth & Powerful", the voice every Forge course uses.
V = "eleven:1S5D8qkOhodSWhgvRavU"
VOICE = {
    "provider": "elevenlabs",
    "id": "1S5D8qkOhodSWhgvRavU",
    "name": "Coach Ray (Nick - Warm, Smooth & Powerful)",
    "model": "eleven_v4",
}
DARK = {"kind": "color", "color": "#1B1E23"}
PACK = "hospitality"


def slide(id, title, layout, narr, blocks, transition="slide", bg=None, notes=""):
    s = {
        "id": id,
        "title": title,
        "layout": layout,
        "transition": transition,
        "blocks": blocks,
        "narration": {"script": narr, "voice": V},
    }
    if bg:
        s["background"] = bg
    if notes:
        s["notes"] = notes
    return s


def pic(id, key, alt):
    return {"type": "picture", "id": id, "assetRef": f"picture:{key}", "alt": alt}


def bul(id, items):
    return {"type": "bullets", "id": id, "items": items}


def txt(id, t):
    return {"type": "text", "id": id, "text": t}


def call(id, tone, t):
    return {"type": "callout", "id": id, "tone": tone, "text": t}


def cap(id, t):
    """The five-word action caption every slide carries, so a learner watching on a muted
    phone still gets the one thing to do (adult-learning review, SHOULD 5)."""
    return {"type": "text", "id": id, "text": t}


def beat(id, prompt, picture, alt, choices):
    """A story-mode beat: a photo, the moment, and choices with what happens next.
    Story mode rewinds a wrong call, and the photo carries the scene for learners who
    read little (Jay 2026-12-16: favour photos)."""
    return {
        "id": id,
        "prompt": prompt,
        "imageUrl": f"picture:{picture}",
        "imageAlt": alt,
        "choices": [
            {"id": c[0], "text": c[1], "isCorrect": c[2], "outcome": c[3], "feedback": c[4]}
            for c in choices
        ],
    }


def card(id, label, picture, alt=None):
    """A drag-and-drop photo card with a short spoken label."""
    c = {"id": id, "label": label, "imageUrl": f"picture:{picture}"}
    if alt:
        c["imageAlt"] = alt
    return c


def lesson(kind, **kw):
    return dict({"type": kind}, **kw)


def course(title, prefix, desc, summary, tags, pictures, decks, games, quiz, modules, **extra):
    c = {
        "format": 1,
        "pack": PACK,
        "version": "0.1.0",
        "category": "hospitality",
        "assetPrefix": prefix,
        "title": title,
        "description": desc,
        "summary": summary,
        "tags": tags,
        "cover": "cover",
        "voice": VOICE,
        "review": {
            "status": "draft",
            "reviewer": "",
            "credential": "",
            "reviewedOn": "",
            "notes": "Drafted by Claude for Jay's technical review (OSHA #501 trainer).",
        },
        "pictures": {k: {"file": f"{k}.jpg"} for k in pictures},
        "videos": {},
        "decks": decks,
        "games": games,
        "quiz": quiz,
        "modules": modules,
    }
    c.update(extra)
    return c


def quiz_item(id, objective, prompt, options, key, ok, no, critical=False, image=None, cite=""):
    """One final-check item. `options` is a list of (text, picture or None, alt).
    `ok` is said when right; `no` credits the reasonable wrong answer before correcting
    it, so learners who chose it keep trusting the check."""
    opts = []
    for j, (text, picture, alt) in enumerate(options):
        o = {"id": "abcd"[j], "text": text}
        if j == key:
            o["isCorrect"] = True
        if picture:
            o["image"] = {"src": f"picture:{picture}", "alt": alt}
        opts.append(o)
    q = {
        "id": id,
        "objective": objective,
        "type": "mcq",
        "prompt": prompt,
        "points": 1,
        "options": opts,
        "answerKey": [],
        "feedback": {
            "correct": ok + (f" [{cite}]" if cite else ""),
            "incorrect": no + (f" [{cite}]" if cite else ""),
        },
    }
    if critical:
        q["critical"] = True
    if image:
        q["image"] = {"src": f"picture:{image[0]}", "alt": image[1]}
    return q


def spread(questions, seed):
    """Move each mcq's key to a seeded slot so keys spread over A-D, and refuse a key
    that is the longest option (length is the strongest non-content cue)."""
    counts = {"a": 0, "b": 0, "c": 0, "d": 0}
    for i, q in enumerate(questions):
        if q["type"] != "mcq":
            continue
        opts = q["options"]
        right = next(o for o in opts if o.get("isCorrect"))
        longest = max(len(o["text"]) for o in opts)
        if right["text"] and len(right["text"]) == longest and len(opts) > 2:
            raise SystemExit(f"{q['id']}: the key is the longest option: {right['text']!r}")
        rest = [o for o in opts if o is not right]
        t = random.Random(seed + i).randrange(len(opts))
        new = rest[:t] + [right] + rest[t:]
        q["options"] = [dict(o, id="abcd"[j]) for j, o in enumerate(new)]
        counts["abcd"[t]] += 1
    print("keys spread:", counts)
    return questions


def used_pictures(c):
    used = set()
    for d in c["decks"].values():
        for s in d:
            for b in s["blocks"]:
                if b.get("assetRef", "").startswith("picture:"):
                    used.add(b["assetRef"][8:])
            if s.get("background", {}).get("assetRef"):
                used.add(s["background"]["assetRef"][8:])

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if isinstance(v, str) and v.startswith("picture:"):
                    used.add(v[8:])
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(c["games"])
    walk(c["quiz"])
    return used


def write(c, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    used = used_pictures(c)
    missing = used - set(c["pictures"])
    if missing:
        raise SystemExit(f"{c['title']}: pictures used but not listed: {sorted(missing)}")
    unused = set(c["pictures"]) - used - {"cover"}
    (folder / "course.json").write_text(json.dumps(c, indent=2, ensure_ascii=False) + "\n")
    words = sum(len(s["narration"]["script"].split()) for d in c["decks"].values() for s in d)
    print(f"{c['title']}: {words} narration words (~{round(words / 150, 1)} min), "
          f"{len(c['quiz']['questions'])} final items, unused pictures: {sorted(unused) or 'none'}")
    # The bank as its own file too, like every library lesson (objective per item).
    bank = {"lesson": c["title"], "status": "draft for Jay's review", "items": c["quiz"]["questions"]}
    (folder / "exam-bank.json").write_text(json.dumps(bank, indent=2, ensure_ascii=False) + "\n")
    # CI runs `prettier --check .`, and prettier folds short arrays onto one line where
    # json.dumps doesn't. Format here so a rebuild never leaves a red CI run behind.
    try:
        subprocess.run(["npx", "--yes", "prettier@~3.4.0", "--write", "--log-level", "warn",
                        str(folder / "course.json"), str(folder / "exam-bank.json")], check=True)
    except (OSError, subprocess.CalledProcessError):
        print("prettier not run: do `npx prettier --write` on the course folder before committing")
