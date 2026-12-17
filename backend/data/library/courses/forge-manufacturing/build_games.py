r"""Build the Forge game files (forge-sim format 3) from each lesson's game configs.

Run from this folder:
    python3 build_games.py && npx prettier --no-error-on-unmatched-pattern --write \
        ../../general-industry/*/games \
        "../../general-industry/*/i18n/*/games" games.json

The lessons live in the shared library (../../general-industry/<topic>/, see manifest.json
for this course's order). Every lesson game becomes one scoring file,
<topic>/games/<key>.game.json, with the id "<topic>.<key>", plus <key>.view.json, the
text and pictures the Unity screen shows (from course.json, and from each translation in
i18n/<lang>/). games.json lists them all with the lesson number and template. The
scoring file holds only what decides the score; the view file is
the lesson's own config, answers and findings included (the screen reveals them at the
end), so a run's score always comes from the server's replay, never from the screen.

How the old web game kinds map to the Unity templates (docs/forge-games-rules.md):

    inspect_hotspots -> hazard_hunt      (each hazard's reason is its own finding)
    sort_buckets     -> conveyor_sort    (3 waves from 6 cards, 1 hold slot)
    match_pairs      -> switchboard      (question lights up, patch to its answer)
    scenario_cards   -> shift_call       (one beat per scenario)
    procedure        -> procedure_bench  (hazards become traps, faults conditions)

Critical items are set in CRITICAL below, from the answer keys (life-safety calls only).
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Games whose answer keys the CSP content review (2026-12-11) flagged as MUST FIX.
# They are built so the library is complete, but marked held until the fix lands.
HELD: dict[tuple[str, str], str] = {}

# Items that fail the run when answered wrong: (lesson, game) -> ids.
CRITICAL: dict[tuple[str, str], set[str]] = {
    # Life-safety calls only: a wrong answer here could kill or maim, so it fails the run.
    # Approved by Jay (OSHA #501 trainer) 2026-12-11 ("approve all").
    ("osha", "apply"): {"blocked"},
    ("walking_surfaces", "apply"): {"chain"},
    ("walking_surfaces", "ladder"): {"bent", "crack"},
    ("exit_fire", "apply"): {"drill"},
    ("exit_fire", "hunt"): {"chain"},
    ("exit_fire", "fight"): {"wall", "smoke", "blocked", "water"},
    ("exit_fire", "classes"): {"c"},
    ("electrical", "apply"): {"shock", "cord"},
    ("electrical", "who"): {"open", "rewire", "test"},
    ("ppe", "apply"): {"beard"},
    ("hazcom", "apply"): {"mix"},
    ("loto", "apply"): {"lone-lock", "quick-jam"},
    ("machine_guarding", "apply"): {"zip", "chips"},
    ("pit", "apply"): {"move", "cross"},
    ("pit", "dodont"): {"under", "ride"},
    ("materials_handling", "apply"): {"upright"},
    ("materials_handling", "safe"): {"under"},
    ("hazmat_dust", "apply"): {"pour"},
    ("hazmat_dust", "spill"): {"unknown", "fumes", "hurt"},
    ("confined_spaces", "apply"): {"tool", "down"},
    ("safety_programs", "apply"): {"stop"},
}

# Par time per item, in ms, and the floor per item below which a run can't be real.
PAR_MS = {"hazard_hunt": 15000, "conveyor_sort": 6000, "switchboard": 8000, "shift_call": 30000}
MIN_MS_PER_ITEM = 800


def hunt(cfg: dict, critical: set[str]) -> tuple[dict, int]:
    spots, reasons = [], []
    for s in cfg["spots"]:
        spot = {"id": s["id"]}
        if s["defect"]:
            spot["reason"] = s["id"]
            reasons.append(s["id"])
            if s["id"] in critical:
                spot["critical"] = True
        spots.append(spot)
    if len(reasons) < 2:
        reasons.append("none-of-these")
    tags = min(len([s for s in spots if "reason" in s]) + 1, len(spots))
    return {"template": "hazard_hunt", "reasons": reasons, "tags": tags, "spots": spots}, len(spots)


def conveyor(cfg: dict, critical: set[str]) -> tuple[dict, int]:
    items = []
    for bucket in cfg["buckets"]:
        for cid in bucket["correctCardIds"]:
            item = {"id": cid, "to": bucket["id"]}
            if cid in critical:
                item["critical"] = True
            items.append(item)
    order = {c["id"]: i for i, c in enumerate(cfg["cards"])}
    items.sort(key=lambda i: order[i["id"]])
    waves = 3 if len(items) >= 6 else (2 if len(items) >= 4 else 1)
    game = {
        "template": "conveyor_sort",
        "bins": [b["id"] for b in cfg["buckets"]],
        "items": items,
        "waves": waves,
        "holdSlots": 1,
    }
    return game, len(items)


def switchboard(cfg: dict, critical: set[str]) -> tuple[dict, int]:
    calls = []
    for pair in cfg["pairs"]:
        call = {"id": pair["id"], "to": pair["answer"]["id"]}
        if pair["id"] in critical:
            call["critical"] = True
        calls.append(call)
    game = {
        "template": "switchboard",
        "sockets": [p["answer"]["id"] for p in cfg["pairs"]],
        "calls": calls,
    }
    return game, len(calls)


def shift_call(cfg: dict, critical: set[str]) -> tuple[dict, int]:
    beats = []
    for sc in cfg["scenarios"]:
        (right,) = [c["id"] for c in sc["choices"] if c["isCorrect"]]
        beat = {"id": sc["id"], "choices": [c["id"] for c in sc["choices"]], "correct": right}
        if sc["id"] in critical:
            beat["critical"] = True
        beats.append(beat)
    return {"template": "shift_call", "beats": beats}, len(beats)


def procedure_bench(proc: dict, topic: str) -> dict:
    steps = []
    for s in proc["steps"]:
        step = {"id": s["id"], "critical": True}
        if s.get("after"):
            step["after"] = s["after"]
        if s.get("onlyWhen"):
            step["onlyWhen"] = s["onlyWhen"]
        steps.append(step)
    return {
        "id": f"{topic}.breakout",
        "format": 3,
        "passScore": proc["passScore"],
        "parTimeMs": proc["minutes"] * 60_000 // 2,
        "minDurationMs": len(steps) * 1500,
        "game": {
            "template": "procedure_bench",
            "criticalCap": 60,
            "steps": steps,
            "traps": [
                {"id": h["id"], "critical": bool(h.get("critical"))} for h in proc["hazards"]
            ],
            "conditions": [{"id": f["id"], "weight": f.get("weight", 1)} for f in proc["faults"]],
        },
    }


BUILDERS = {
    "inspect_hotspots": hunt,
    "sort_buckets": conveyor,
    "match_pairs": switchboard,
    "scenario_cards": shift_call,
}


def find_procedure(node):
    if isinstance(node, dict):
        if node.get("type") == "procedure" and "procedure" in node:
            return node["procedure"]
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            found = find_procedure(child)
            if found:
                return found
    return None


def write(path: Path, data: dict) -> None:
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


def _picture_refs(node) -> set[str]:
    if isinstance(node, dict):
        return set().union(*(_picture_refs(v) for v in node.values())) if node else set()
    if isinstance(node, list):
        return set().union(*(_picture_refs(v) for v in node)) if node else set()
    if isinstance(node, str) and node.startswith("picture:"):
        return {node.split(":", 1)[1]}
    return set()


def view(game_id: str, lang: str, title: str, kind: str, config: dict, data: dict) -> dict:
    """What the Unity screen shows for a game: its text and pictures, never the key.

    The config is the lesson's own game config (labels, findings, feedback), so a
    translated i18n/<lang>/course.json gives a translated view with the same ids.
    """
    pictures = data.get("pictures", {})
    refs = sorted(_picture_refs(config))
    return {
        "id": game_id,
        "lang": lang,
        "title": title,
        "kind": kind,
        "config": config,
        "pictures": {ref: pictures[ref]["file"] for ref in refs if ref in pictures},
    }


def with_room(config: dict, room_file: Path) -> dict:
    """The lesson's game config plus its 3D room, if it has one.

    `<key>.room.json` beside the game (and i18n/<lang>/games/<key>.room.json for a
    translation) holds only what the Unity room screen needs: config.scene, the play
    mode, which device offers which choice, Coach Ray's clips. It lives outside
    course.json so the web version of the same game never sees it. The English room
    stands in for a translation that has no room file yet.
    """
    if not room_file.is_file():
        return config
    return {**config, **json.loads(room_file.read_text())}


def write_views(folder: Path, key: str, game_id: str, english: dict, pick) -> None:
    """games/<key>.view.json in English, plus i18n/<lang>/games/<key>.view.json for every
    translation of the lesson that has this game."""
    title, kind, config = pick(english)
    room = folder / "games" / f"{key}.room.json"
    config = with_room(config, room)
    write(folder / "games" / f"{key}.view.json", view(game_id, "en", title, kind, config, english))
    for lang_dir in sorted((folder / "i18n").glob("*/course.json")):
        data = json.loads(lang_dir.read_text())
        try:
            title, kind, config = pick(data)
        except (KeyError, TypeError):
            continue
        lang = lang_dir.parent.name
        local_room = lang_dir.parent / "games" / f"{key}.room.json"
        config = with_room(config, local_room if local_room.is_file() else room)
        doc = view(game_id, lang, title, kind, config, data)
        write(lang_dir.parent / "games" / f"{key}.view.json", doc)


def _game_text(data: dict, key: str) -> tuple[str, str, dict]:
    entry = data["games"][key]
    return entry["title"], entry["config"]["kind"], entry["config"]


def _critical_ids(game: dict) -> set[str]:
    rows = [r for k in ("spots", "items", "calls", "beats") for r in game.get(k, [])]
    return {r["id"] for r in rows if r.get("critical")}


def main() -> None:
    course = json.loads((HERE / "manifest.json").read_text())
    library = HERE.parent.parent / course["library"]
    manifest = []
    seen: set[tuple[str, str]] = set()
    for number, topic in enumerate(course["lessons"], start=1):
        folder = library / topic
        data = json.loads((folder / "course.json").read_text())
        for key, entry in data.get("games", {}).items():
            cfg = entry["config"]
            critical = CRITICAL.get((topic, key), set())
            game, count = BUILDERS[cfg["kind"]](cfg, critical)
            template = game["template"]
            missing = critical - _critical_ids(game)
            assert not missing, f"{topic}.{key}: CRITICAL ids not in the game: {sorted(missing)}"
            seen.add((topic, key))
            doc = {
                "id": f"{topic}.{key}",
                "format": 3,
                "passScore": cfg.get("passMark", 80),
                "parTimeMs": PAR_MS[template] * count,
                "minDurationMs": MIN_MS_PER_ITEM * count,
                "game": game,
            }
            write(folder / "games" / f"{key}.game.json", doc)
            write_views(
                folder,
                key,
                doc["id"],
                data,
                lambda d, k=key: _game_text(d, k),
            )
            manifest.append((number, topic, key, template, entry["title"]))
        proc = find_procedure(data)
        if proc:
            write(folder / "games" / "breakout.game.json", procedure_bench(proc, topic))
            write_views(
                folder,
                "breakout",
                f"{topic}.breakout",
                data,
                lambda d: (find_procedure(d)["title"], "procedure", find_procedure(d)),
            )
            manifest.append((number, topic, "breakout", "procedure_bench", proc["title"]))

    unused = set(CRITICAL) - seen
    assert not unused, f"CRITICAL names games that don't exist: {sorted(unused)}"
    rows = [
        {
            "id": f"{topic}.{key}",
            "lesson": number,
            "topic": topic,
            "key": key,
            "file": f"{course['library']}/{topic}/games/{key}.game.json",
            "template": template,
            "title": title,
            "status": "held" if (topic, key) in HELD else "ready",
            **({"heldFor": HELD[(topic, key)]} if (topic, key) in HELD else {}),
        }
        for number, topic, key, template, title in manifest
    ]
    write(HERE / "games.json", {"format": 3, "course": course["id"], "games": rows})
    held = sum(r["status"] == "held" for r in rows)
    print(f"{len(rows)} games ({held} held for content fixes)")


if __name__ == "__main__":
    main()
