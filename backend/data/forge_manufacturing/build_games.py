"""Build the Forge game files (forge-sim format 3) from each lesson's game configs.

Run from this folder:  python3 build_games.py && npx prettier --write l*/games games

Every lesson game becomes one scoring file, lNN_<slug>/games/<key>.game.json, and
games/manifest.json lists them all with the lesson and template they came from. The
scoring file holds only what decides the score; labels, pictures and feedback stay in
the lesson's course.json, where the Unity kit reads them by the same key.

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
HELD = {
    ("l02_walking_surfaces", "hunt"): "Picture shows a boxed-in extinguisher the key calls fine.",
    ("l12_hazmat_dust", "hunt"): "Sparking grinder has no spot; unrated shop vac is keyed fine.",
    ("l13_confined_spaces", "hunt"): "Blank sign and unused gas meter are keyed fine.",
    ("l05_ppe", "pick"): "Pair 'under an overhead crane -> hard hat' needs rewording.",
    ("l07_loto", "breakout"): "Verify step overclaims zero energy (add gauges, voltage test).",
}

# Items that fail the run when answered wrong: (lesson, game) -> ids.
CRITICAL: dict[tuple[str, str], set[str]] = {
    # Life-safety calls only: a wrong answer here could kill or maim, so it fails the run.
    # Approved by Jay (OSHA #501 trainer) 2026-12-11 ("approve all").
    ("l01_osha", "apply"): {"blocked"},
    ("l02_walking_surfaces", "apply"): {"chain"},
    ("l02_walking_surfaces", "ladder"): {"bent", "crack"},
    ("l03_exit_fire", "apply"): {"drill"},
    ("l03_exit_fire", "hunt"): {"chain"},
    ("l03_exit_fire", "fight"): {"wall", "smoke", "blocked", "water"},
    ("l03_exit_fire", "classes"): {"c"},
    ("l04_electrical", "apply"): {"shock", "cord"},
    ("l04_electrical", "who"): {"open", "rewire", "test"},
    ("l05_ppe", "apply"): {"beard"},
    ("l06_hazcom", "apply"): {"mix"},
    ("l07_loto", "apply"): {"lone-lock", "quick-jam"},
    ("l08_machine_guarding", "apply"): {"zip", "chips"},
    ("l09_pit", "apply"): {"move", "cross"},
    ("l09_pit", "dodont"): {"under", "ride"},
    ("l10_materials_handling", "apply"): {"upright"},
    ("l10_materials_handling", "safe"): {"under"},
    ("l12_hazmat_dust", "apply"): {"pour"},
    ("l12_hazmat_dust", "spill"): {"unknown", "fumes", "hurt"},
    ("l13_confined_spaces", "apply"): {"tool", "down"},
    ("l14_safety_programs", "apply"): {"stop"},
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


def procedure_bench(proc: dict) -> dict:
    steps = []
    for s in proc["steps"]:
        step = {"id": s["id"], "critical": True}
        if s.get("after"):
            step["after"] = s["after"]
        if s.get("onlyWhen"):
            step["onlyWhen"] = s["onlyWhen"]
        steps.append(step)
    return {
        "id": "l07_loto.breakout",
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


def _critical_ids(game: dict) -> set[str]:
    rows = [r for k in ("spots", "items", "calls", "beats") for r in game.get(k, [])]
    return {r["id"] for r in rows if r.get("critical")}


def main() -> None:
    manifest = []
    seen: set[tuple[str, str]] = set()
    for course in sorted(HERE.glob("l[0-9][0-9]_*/course.json")):
        lesson = course.parent.name
        data = json.loads(course.read_text())
        for key, entry in data.get("games", {}).items():
            cfg = entry["config"]
            critical = CRITICAL.get((lesson, key), set())
            game, count = BUILDERS[cfg["kind"]](cfg, critical)
            template = game["template"]
            marked = _critical_ids(game)
            missing = critical - marked
            assert not missing, f"{lesson}.{key}: CRITICAL ids not in the game: {sorted(missing)}"
            seen.add((lesson, key))
            doc = {
                "id": f"{lesson}.{key}",
                "format": 3,
                "passScore": cfg.get("passMark", 80),
                "parTimeMs": PAR_MS[template] * count,
                "minDurationMs": MIN_MS_PER_ITEM * count,
                "game": game,
            }
            write(course.parent / "games" / f"{key}.game.json", doc)
            manifest.append((lesson, key, template, entry["title"]))
        proc = find_procedure(data)
        if proc:
            write(course.parent / "games" / "breakout.game.json", procedure_bench(proc))
            manifest.append((lesson, "breakout", "procedure_bench", proc["title"]))

    unused = set(CRITICAL) - seen
    assert not unused, f"CRITICAL names games that don't exist: {sorted(unused)}"
    rows = [
        {
            "lesson": lesson,
            "key": key,
            "file": f"{lesson}/games/{key}.game.json",
            "template": template,
            "title": title,
            "status": "held" if (lesson, key) in HELD else "ready",
            **({"heldFor": HELD[(lesson, key)]} if (lesson, key) in HELD else {}),
        }
        for lesson, key, template, title in manifest
    ]
    write(HERE / "games" / "manifest.json", {"format": 3, "games": rows})
    held = sum(r["status"] == "held" for r in rows)
    print(f"{len(rows)} games ({held} held for content fixes)")


if __name__ == "__main__":
    main()
