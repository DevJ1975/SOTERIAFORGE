#!/usr/bin/env python3
"""Write the Lockout Breakout 3D bay layout (Assets/ForgeGames/Loto3D/case-packer.layout.json).

Run from games/forge-unity:   python3 "Tools~/loto3d/make_layout.py"

The layout is the one source of truth for the bay: the Unity builder
(Assets/Editor/HazcomScenes.cs, menu Soteria Forge > LOTO 3D > Build Bay) and the
three.js preview (Tools~/hazcom3d/preview) both read it. Never hand-edit the JSON:
change this script (the room, stands, spots and beats) or models.py (the machines,
modelled with Fable 5.2's help) and re-run.

Coordinates are Unity's, in real metres: y up, the learner starts near z -3.6
looking toward +z (the far wall, z +4.5), and +x is their right. The case packer sits
in the middle of the bay; power is on the far wall; air and hydraulics are on the
right; the mezzanine sub-panel is on the left wall.

How the bay talks to the game: every tappable device is a spot whose id is listed in
the view's config.devices (games/breakout.view.json); every step and shortcut id of
the rulebook (games/breakout.game.json) has a beat here saying what the bay does
when the learner picks it. "condition:<id>" beats set the bay up for the run's site
condition (a charged accumulator, the unlisted feed).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent
OUT = PROJECT / "Assets" / "ForgeGames" / "Loto3D" / "case-packer.layout.json"

sys.path.insert(0, str(HERE))
import models  # noqa: E402  (the machines: Fable 5.2 assisted)

ROOM = {"size": [12, 5.0, 9], "floor": "concrete_floor_worn_001", "walls": "concrete_wall_004",
        "floorTile": 2.0, "wallTile": 2.5, "hdri": "empty_warehouse_01"}

# Where the learner can stand (eye height about 1.6 m). Seven stands, left to right on
# the stand bar. Yaw 0 looks at the far wall; pitch is degrees down.
STANDS = [
    {"id": "line", "label": "Line", "pos": [0.2, 1.65, -3.4], "yaw": -4, "pitch": 10},
    {"id": "panel", "label": "Panel", "pos": [-1.5, 1.6, -1.3], "yaw": 8, "pitch": 18},
    {"id": "mezz", "label": "Sub-panel", "pos": [-4.0, 1.6, -0.9], "yaw": -62, "pitch": 8},
    {"id": "power", "label": "Power", "pos": [-3.6, 1.6, 2.6], "yaw": -12, "pitch": 6},
    {"id": "hpu", "label": "Hydraulics", "pos": [1.9, 1.65, 1.9], "yaw": 32, "pitch": 17},
    {"id": "lift", "label": "Elevator", "pos": [2.4, 1.6, -1.3], "yaw": 6, "pitch": 8},
    {"id": "air", "label": "Air", "pos": [3.2, 1.6, -1.6], "yaw": 34, "pitch": 12},
]

# Tappable devices: spot id -> the parts that make it up, where it's seen from, how
# close the camera leans in (metres) and how high (lift). Ids match models.py.
SPOTS = [
    {"id": "procedure", "props": ["cp-procedure"], "stand": "line", "close": 0.7},
    {"id": "crew", "props": ["crew-a-work", "crew-b-work"], "stand": "line", "close": 3.2},
    {"id": "panel", "props": ["op-box", "op-face"], "stand": "panel", "close": 0.75},
    {"id": "guard", "props": ["cp-guard-door", "cp-interlock"], "stand": "panel", "close": 1.5},
    {"id": "mezz-panel", "props": ["mp-box"], "stand": "mezz", "close": 1.0},
    {"id": "disconnect", "props": ["disc-box"], "stand": "power", "close": 0.95},
    {"id": "station", "props": ["station"], "stand": "power", "close": 1.2},
    {"id": "hpu-disconnect", "props": ["hpud-box"], "stand": "hpu", "close": 0.95},
    {"id": "elevator", "props": ["el-plate", "el-mast-l", "el-mast-r"], "stand": "lift", "close": 2.0},
    {"id": "accumulator", "props": ["acc-shell", "acc-gauge"], "stand": "lift", "close": 0.8},
    {"id": "air-drop", "props": ["air-body", "air-gauge", "air-frl"], "stand": "air", "close": 0.8},
]


def beats(s: dict) -> dict:
    """What the bay does for each step and shortcut. s = models.STATES (pivot poses)."""
    locks = ["disc-lock", "disc-tag", "air-lock", "air-tag", "hpud-lock", "hpud-tag"]
    return {
        # Steps
        "prepare": {"stand": "line"},
        "notify": {"hide": ["crew-a-work", "crew-b-work"], "show": ["crew-a-clear", "crew-b-clear"], "stand": "line"},
        "shutdown": {"hide": ["op-lamp"], "sfx": "stop-slam", "tone": "line-idle"},
        "isolate-electric": {"anim": [{"id": "disc-handle", "rot": s["disc-handle"]["off"], "secs": 0.45}], "sfx": "disconnect-clunk"},
        "isolate-air": {"anim": [{"id": "air-handle", "rot": s["air-handle"]["closed"], "secs": 0.4}], "sfx": "valve-turn"},
        "isolate-hpu": {"anim": [{"id": "hpud-handle", "rot": s["hpud-handle"]["off"], "secs": 0.45}], "sfx": "disconnect-clunk", "tone": "room-hum"},
        "isolate-unlisted": {"anim": [{"id": "mp-handle", "rot": s["mp-handle"]["off"], "secs": 0.45}],
                             "show": ["mp-lock", "mp-tag", "mp-note"], "sfx": "lock-click"},
        # A tag-only shortcut earlier in the run is replaced by the real lock and tag.
        "apply-locks": {"show": locks, "hide": ["air-tag-only"], "sfx": "lock-click"},
        "lower-elevator": {"anim": [{"id": "el-carriage", "pos": s["el-carriage"]["down"], "secs": 2.8}], "sfx": "hydraulic-lower", "stand": "lift"},
        "bleed-air": {"anim": [{"id": "air-needle", "rot": s["air-needle"]["zero"], "secs": 2.2},
                               {"id": "air-bleed", "rot": s["air-bleed"]["open"], "secs": 0.3}], "sfx": "pressure-bleed"},
        "bleed-accumulator": {"anim": [{"id": "acc-needle", "rot": s["acc-needle"]["zero"], "secs": 2.6}], "sfx": "pressure-bleed"},
        "verify": {"sfx": "start-dead", "stand": "panel"},
        # Shortcuts: a near miss, never an injury.
        "stop-and-reach": {"anim": [{"id": "cp-jam", "pos": s["cp-jam"]["lurch"], "secs": 0.18}], "sfx": "near-miss", "stand": "panel"},
        "guard-interlock": {"hide": ["cp-guard-door"], "show": ["cp-guard-door-open"], "sfx": "near-miss", "stand": "line"},
        "under-elevator": {"anim": [{"id": "el-carriage", "pos": s["el-carriage"]["drop"], "secs": 0.22}], "sfx": "near-miss", "stand": "lift"},
        "share-lock": {"show": ["disc-lock-rosa", "disc-tag-rosa"], "sfx": "lock-click"},
        "tag-only": {"show": ["air-tag-only"], "sfx": "tag-place"},
        "skip-verify": {},
        # Site conditions, played when the run starts.
        "condition:unlisted-feed": {"show": ["mp-trace", "mp-glow"]},
        "condition:accumulator": {"anim": [{"id": "acc-needle", "rot": s["acc-needle"]["charged"], "secs": 0}]},
    }


# Hidden at the start; beats show them.
HIDDEN = [
    "crew-a-clear", "crew-b-clear", "cp-guard-door-open",
    "disc-lock", "disc-tag", "disc-lock-rosa", "disc-tag-rosa",
    "air-lock", "air-tag", "air-tag-only", "hpud-lock", "hpud-tag",
    "mp-lock", "mp-tag", "mp-note", "mp-trace", "mp-glow",
]


def dressing() -> dict:
    """The rest of the plant: lights, floor lines, Poly Haven clutter, the banner."""
    props = [
        {"id": "lamp-1", "model": "hanging_industrial_lamp", "pos": [-2.5, 5.0, 0.8], "hang": True, "emissive": [1.0, 0.95, 0.85, 2.5]},
        {"id": "lamp-2", "model": "hanging_industrial_lamp", "pos": [0.5, 5.0, 1.0], "hang": True, "emissive": [1.0, 0.95, 0.85, 2.5]},
        {"id": "lamp-3", "model": "hanging_industrial_lamp", "pos": [3.2, 5.0, 1.4], "hang": True, "emissive": [1.0, 0.95, 0.85, 2.5]},
        {"id": "lamp-4", "model": "hanging_industrial_lamp", "pos": [-4.5, 5.0, 3.0], "hang": True, "emissive": [1.0, 0.95, 0.85, 2.5]},
        {"id": "tool-cart", "model": "tool_cart", "pos": [4.9, 0, 2.6], "rotY": -90},
        {"id": "tool-chest", "model": "metal_tool_chest", "pos": [5.5, 0, 3.9], "rotY": -90},
        {"id": "compressor", "model": "old_military_compressor", "pos": [5.2, 0, -2.6], "rotY": -100},
        {"id": "crates-1", "model": "plastic_crate_02", "pos": [-5.4, 0, -3.4], "rotY": 10},
        {"id": "crates-2", "model": "plastic_crate_02", "pos": [-5.4, 0.3, -3.4], "rotY": 4},
        {"id": "boxes-1", "model": "cardboard_box_01", "pos": [-4.9, 0, -3.8], "rotY": 30},
        {"id": "hand-truck", "model": "hand_truck", "pos": [-5.6, 0, 2.2], "rotY": 80},
        # No extinguisher here: the only Poly Haven one carries Korean lettering.
    ]
    decals = [
        # Yellow aisle lines around the line, like a painted plant floor.
        {"id": "line-front", "tex": "loto-floor-line", "pos": [0, 0.004, -0.7], "rotY": 0, "size": [9.6, 0.1], "floor": True},
        {"id": "line-back", "tex": "loto-floor-line", "pos": [0, 0.004, 3.3], "rotY": 0, "size": [9.6, 0.1], "floor": True},
        {"id": "station", "tex": "loto-station", "pos": [-2.95, 1.45, 4.47], "rotY": 180, "size": [0.9, 0.7]},
        # People: stand-in cut-outs until wave 2's photo cut-outs replace the art (same names).
        {"id": "crew-a-work", "tex": "loto-packer-a-work", "pos": [-3.2, 0.85, 0.35], "rotY": 180, "size": [0.68, 1.7], "cutout": True},
        {"id": "crew-b-work", "tex": "loto-packer-b-work", "pos": [-2.4, 0.85, 1.7], "rotY": 180, "size": [0.68, 1.7], "cutout": True},
        {"id": "crew-a-clear", "tex": "loto-packer-a-clear", "pos": [-4.7, 0.85, -1.6], "rotY": 200, "size": [0.68, 1.7], "cutout": True},
        {"id": "crew-b-clear", "tex": "loto-packer-b-clear", "pos": [-3.9, 0.85, -2.0], "rotY": 170, "size": [0.68, 1.7], "cutout": True},
        {"id": "rosa", "tex": "loto-rosa", "pos": [-2.7, 0.85, -0.3], "rotY": 160, "size": [0.68, 1.7], "cutout": True},
        {"id": "banner", "tex": "banner-trainovations", "art": "Hazcom3D", "pos": [0.6, 3.6, 4.47], "rotY": 180, "size": [2.7, 0.72]},
    ]
    lights = [
        {"pos": [-2.5, 4.3, 0.8], "color": [1.0, 0.93, 0.82], "intensity": 3.2, "range": 9},
        {"pos": [0.5, 4.3, 1.0], "color": [1.0, 0.93, 0.82], "intensity": 3.2, "range": 9},
        {"pos": [3.2, 4.3, 1.4], "color": [1.0, 0.93, 0.82], "intensity": 3.0, "range": 9},
        {"pos": [-4.5, 4.3, 3.0], "color": [1.0, 0.93, 0.82], "intensity": 2.6, "range": 8},
        {"pos": [0, 3.8, -3.0], "color": [0.9, 0.95, 1.0], "intensity": 1.6, "range": 8},
    ]
    return {"props": props, "decals": decals, "lights": lights}


def main() -> None:
    parts = models.build()
    extra = dressing()
    layout = {
        "about": "Lockout Breakout 3D (Forge Manufacturing L7 LOTO, procedure_bench in hands mode). "
        "Written by Tools~/loto3d/make_layout.py; machines from Tools~/loto3d/models.py. "
        "Same conventions as Hazcom3D/storeroom.layout.json, plus pivots (hinges beats turn or move), "
        "parent (a part that hangs on a pivot), shape cylinder, rotX/rotY on boxes and anim/sfx/tone on beats.",
        "scene": "LotoCasePacker",
        "art": "Loto3D",
        "room": ROOM,
        "roomTone": "line-run",
        "materials": {},
        "pivots": parts["pivots"],
        "props": extra["props"] + parts["props"],
        "boxes": parts["boxes"],
        "decals": extra["decals"] + parts["decals"],
        "lights": extra["lights"],
        "stands": STANDS,
        "spots": SPOTS,
        "beats": beats(models.STATES),
        "hidden": HIDDEN,
    }
    # Every id a spot, beat or hidden list names must exist: catch a typo here, not in Unity.
    ids = {x["id"] for k in ("pivots", "props", "boxes", "decals") for x in layout[k]}
    missing = set()
    for s in SPOTS:
        missing |= {p for p in s["props"] if p not in ids}
    for b in layout["beats"].values():
        missing |= {i for k in ("show", "hide") for i in b.get(k, []) if i not in ids}
        missing |= {a["id"] for a in b.get("anim", []) if a["id"] not in ids}
    missing |= {i for i in HIDDEN if i not in ids}
    dupes = [i for k in ("pivots", "props", "boxes", "decals") for i in [x["id"] for x in layout[k]]]
    dupes = {i for i in dupes if dupes.count(i) > 1}
    if missing or dupes:
        raise SystemExit(f"layout ids missing: {sorted(missing)}  duplicated: {sorted(dupes)}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(layout, indent=2) + "\n")
    print("wrote", OUT.relative_to(PROJECT), f"({len(ids)} objects)")


if __name__ == "__main__":
    main()
