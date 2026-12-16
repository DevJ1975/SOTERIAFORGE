"""Coach Ray read-aloud clips for every Listen button in the hospitality courses.

Jay's rule (2026-12-16): anything a learner can have read to them uses the ElevenLabs
Coach Ray voice, never the device's robot voice. That covers, per course:

- each game's instructions (`config.audioUrl`, the Listen button above the game),
- each story beat: the situation and the choices (`scenario.audioUrl`),
- each story choice: what happened and Ray's coaching (`choice.audioUrl`),
- each final-check question and its answers (`question.audio`).

Three steps, so nothing is recorded twice:

    python3 voice.py scripts <raw dir>       # writes VOICE_<course>_<n>.txt takes
    (record each take once with ElevenLabs, save as VOICE_<course>_<n>.mp3 in raw)
    python3 voice.py apply <raw dir>         # cuts the takes, wires clips into course.json

A take joins up to ~24 clips with "[long pause]" between them. `apply` cuts each take
at its longest pauses (exactly clips - 1 of them), so a short natural pause inside a
sentence never splits a clip. Run `apply` after the builders: it is idempotent and only
adds media fields, so a rebuild followed by `apply` gives the same course.json.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LIB = ROOT / "backend" / "data" / "library" / "hospitality"
COURSES = ["front_to_back", "housekeeping", "kitchen", "nevada"]
PER_TAKE = 24
MAX_CHARS = 2600
JOIN = " [long pause] "


def sentence(text: str) -> str:
    """End a line with a full stop so the voice pauses before the next one."""
    text = text.strip()
    return text if re.search(r"[.!?\u2026]['\"’”)]?$", text) else text + "."


def game_text(config: dict) -> str:
    """What the Listen button says for a game. Mirrors gameSpeech() in the web player,
    so the clip and the device-voice fallback say the same thing."""
    parts = [sentence(config["title"])]
    kind = config["kind"]
    if kind == "sort_buckets":
        parts.append("Drag each card into the box where it belongs.")
        parts.append("The boxes are: " + ", ".join(b["label"] for b in config["buckets"]) + ".")
        parts.append("The cards are: " + ", ".join(c["label"] for c in config["cards"]) + ".")
    elif kind == "match_pairs":
        parts.append("Turn over two cards at a time and find the pairs that go together.")
    elif kind == "inspect_hotspots":
        parts.append("Look at every marked spot on the picture, then decide what to do.")
    elif kind == "scenario_cards":
        parts.append("For each part of the story, pick the best thing to do.")
    return " ".join(parts)


def beat_text(scenario: dict) -> str:
    """The situation, then the choices as Ray would put them to you."""
    choices = [sentence(c["text"]) for c in scenario["choices"]]
    return sentence(scenario["prompt"]) + " What do you do? " + " Or: ".join(choices)


def choice_text(choice: dict) -> str:
    return " ".join(sentence(t) for t in (choice.get("outcome"), choice.get("feedback")) if t)


def question_text(q: dict) -> str:
    # No A/B/C letters: the app may show answers in a different order.
    options = [sentence(o["text"]) for o in q.get("options", []) if o.get("text")]
    return sentence(q["prompt"]) + " Is it: " + " Or: ".join(options)


def clips(course: dict, prefix: str) -> list[tuple[str, str]]:
    """Every clip a course needs, as (file stem, words), in a stable order."""
    out = []
    for gid, game in course["games"].items():
        config = game["config"]
        out.append((f"{prefix}-g-{gid}", game_text(config)))
        if config["kind"] == "scenario_cards":
            for s in config["scenarios"]:
                out.append((f"{prefix}-b-{gid}-{s['id']}", beat_text(s)))
                for c in s["choices"]:
                    out.append((f"{prefix}-c-{gid}-{s['id']}-{c['id']}", choice_text(c)))
    for q in course["quiz"]["questions"]:
        out.append((f"{prefix}-q-{q['id']}", question_text(q)))
    return out


def load(name: str) -> tuple[dict, str]:
    course = json.loads((LIB / name / "course.json").read_text())
    return course, course["assetPrefix"].rstrip("-") + "-ray"


def takes(items):
    """Group clips into takes of at most PER_TAKE clips and about MAX_CHARS characters
    (long takes drift in pace and are slow to re-record if one line is wrong)."""
    out, cur, size = [], [], 0
    for item in items:
        if cur and (len(cur) >= PER_TAKE or size + len(item[1]) > MAX_CHARS):
            out.append(cur)
            cur, size = [], 0
        cur.append(item)
        size += len(item[1]) + len(JOIN)
    return out + ([cur] if cur else [])


def write_scripts(raw: Path) -> None:
    for name in COURSES:
        course, prefix = load(name)
        for n, take in enumerate(takes(clips(course, prefix))):
            text = "[warmly] " + JOIN.join(words for _, words in take)
            (raw / f"VOICE_{name}_{n}.txt").write_text(text)
            print(f"VOICE_{name}_{n}: {len(take)} clips, {len(text)} chars")


def cut(src: Path, count: int, media: Path, stems: list[str]) -> None:
    log = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(src), "-af", "silencedetect=noise=-40dB:d=0.6",
         "-f", "null", "-"],
        capture_output=True, text=True,
    ).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    hh, mm, ss = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log).groups()
    duration = int(hh) * 3600 + int(mm) * 60 + float(ss)
    gaps = [(s, e) for s, e in zip(starts, ends) if s > 0.3 and e < duration - 0.3]
    if len(gaps) < count - 1:
        raise SystemExit(f"{src.name}: {len(gaps)} pauses for {count} clips")
    # The [long pause] gaps are the longest ones; take exactly count - 1, in time order.
    gaps = sorted(sorted(gaps, key=lambda g: g[1] - g[0], reverse=True)[: count - 1])
    cuts = [0.0] + [(s + e) / 2 for s, e in gaps] + [None]
    trim = ("silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
            "silenceremove=start_periods=1:start_threshold=-45dB,areverse,apad=pad_dur=0.3")
    for i, stem in enumerate(stems):
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-ss", f"{cuts[i]:.3f}"]
        if cuts[i + 1] is not None:
            cmd += ["-to", f"{cuts[i + 1]:.3f}"]
        cmd += ["-af", trim, "-ac", "1", "-b:a", "96k", str(media / f"{stem}.mp3")]
        subprocess.run(cmd, check=True)


def apply(raw: Path) -> None:
    for name in COURSES:
        folder = LIB / name
        course, prefix = load(name)
        items = clips(course, prefix)
        for n, take in enumerate(takes(items)):
            src = raw / f"VOICE_{name}_{n}.mp3"
            if not src.exists():
                raise SystemExit(f"missing take {src}")
            cut(src, len(take), folder / "media", [stem for stem, _ in take])
        # Wire each clip in. Game and story clips go through the course's `pictures`
        # list (the loader stores any media file listed there); quiz clips use the
        # loader's `media:<file>` form.
        pictures = course["pictures"]
        for gid, game in course["games"].items():
            config = game["config"]
            stem = f"{prefix}-g-{gid}"
            pictures[stem] = {"file": f"{stem}.mp3"}
            config["audioUrl"] = f"picture:{stem}"
            for s in config.get("scenarios", []) if config["kind"] == "scenario_cards" else []:
                stem = f"{prefix}-b-{gid}-{s['id']}"
                pictures[stem] = {"file": f"{stem}.mp3"}
                s["audioUrl"] = f"picture:{stem}"
                for c in s["choices"]:
                    stem = f"{prefix}-c-{gid}-{s['id']}-{c['id']}"
                    pictures[stem] = {"file": f"{stem}.mp3"}
                    c["audioUrl"] = f"picture:{stem}"
        for q in course["quiz"]["questions"]:
            q["audio"] = f"media:{prefix}-q-{q['id']}.mp3"
        path = folder / "course.json"
        path.write_text(json.dumps(course, indent=2, ensure_ascii=False) + "\n")
        subprocess.run(["npx", "--yes", "prettier@~3.4.0", "--write", str(path)],
                       check=False, capture_output=True)
        print(f"{name}: {len(items)} Coach Ray clips wired in")


if __name__ == "__main__":
    step, raw = sys.argv[1], Path(sys.argv[2])
    {"scripts": write_scripts, "apply": apply}[step](raw)
