#!/usr/bin/env python3
"""Write the Tank Watch room: the tank bay around Tank 4 (Forge Manufacturing Lesson 13).

Tank Watch is a shift call in a 3D room, like HazCom's Spill Bay: nine moments play one
at a time in a shuffled order while a permit crew works on Tank 4. The learner is NOT on
the crew and never goes in. They hit STOP when something goes wrong, make the call and
bet hard hats on it, and a right call shows its result in the room (the supervisor comes,
the rescue beacon turns on, the generator is moved, the pit gets barricaded).

Every beat starts from `reset`, then `<beat>-setup`; `<beat>-a` / `<beat>-b` are the
moments the view plays on its clock, and `<beat>-done` is the right call carried out.
Beat ids (t1..t9) must match games/tankwatch.game.json in the confined_spaces lesson.

Poly Haven has no tank, davit or gas meter, so those are plain boxes and cylinders
(HazcomScenes.Box), sized like the real thing: a 2.2 m horizontal tank on saddles with a
24-inch (0.6 m) manway in its end head. People are ElevenLabs photo cut-outs.

Run from games/forge-unity:   python3 "Tools~/hazcom3d/tank_bay.py"
Writes Assets/ForgeGames/Hazcom3D/tank-bay.layout.json; check it with the three.js
preview (render.mjs layout=tank-bay stand=bay beat=reset,t3-setup,t3-a).
"""

from __future__ import annotations

import json

from machine_line import DARK, OUT, SAFETY_YELLOW, STEEL, box, cyl

GAME = "backend/data/library/general-industry/confined_spaces/games/tankwatch.game.json"

TANK_GRAY = [0.55, 0.57, 0.56]
HEAD_GRAY = [0.5, 0.52, 0.51]
SADDLE = [0.3, 0.31, 0.33]
GEN_YELLOW = [0.92, 0.66, 0.08]
AMBER = [1.0, 0.55, 0.05]

# The tank: end head (with the manway) faces the learner at z = 0.4.
TX, TY, HEAD_Z = -0.8, 1.35, 0.4
MANWAY_Y = 0.95


def tank() -> tuple[list, list]:
    b = [
        cyl("tank-shell", [TX, TY, HEAD_Z + 1.6], [2.2, 2.2, 3.2], TANK_GRAY, "z", 0.45, metal=0.5),
        cyl("tank-head", [TX, TY, HEAD_Z - 0.01], [2.26, 2.26, 0.04], HEAD_GRAY, "z", 0.4, metal=0.5),
        box("saddle-a", [TX, 0, HEAD_Z + 0.5], [1.7, 0.42, 0.3], SADDLE, 0.3, metal=0.4),
        box("saddle-b", [TX, 0, HEAD_Z + 2.7], [1.7, 0.42, 0.3], SADDLE, 0.3, metal=0.4),
        # The manway: a short neck out of the head, and its bolted flange.
        cyl("manway-neck", [TX, MANWAY_Y, HEAD_Z - 0.16], [0.72, 0.72, 0.3], STEEL, "z", 0.5, metal=0.7),
        cyl("manway-flange", [TX, MANWAY_Y, HEAD_Z - 0.32], [0.86, 0.86, 0.04], STEEL, "z", 0.5, metal=0.7),
        # Its cover, unbolted and leaning against the saddle (the entry is being set up).
        box("manway-cover", [TX + 0.75, 0, HEAD_Z - 0.2], [0.8, 0.8, 0.04], STEEL, 0.4, metal=0.7, rotX=-12),
    ]
    d = [
        {"id": "manway-dark", "tex": "tank-manway-dark", "pos": [TX, MANWAY_Y, HEAD_Z - 0.345],
         "rotY": 180, "size": [0.6, 0.6], "cutout": True},
        {"id": "sign-prcs", "tex": "tank-sign-prcs", "pos": [TX + 0.05, 2.16, HEAD_Z - 0.035],
         "rotY": 180, "size": [0.78, 0.52]},
        {"id": "tank-number", "tex": "tank-number", "pos": [TX - 0.62, 1.55, HEAD_Z - 0.035],
         "rotY": 180, "size": [0.44, 0.22], "cutout": True},
    ]
    return b, d


def entry_kit() -> list:
    """What a ready permit entry has at the manway: a davit with a retrieval winch and
    line, a ventilation blower with its duct, and a beacon for the rescue call."""
    post_x = TX + 0.62
    return [
        box("davit-post", [post_x, 0, HEAD_Z - 0.55], [0.08, 1.78, 0.08], SAFETY_YELLOW, 0.4, metal=0.3),
        box("davit-base", [post_x, 0, HEAD_Z - 0.55], [0.4, 0.04, 0.4], SAFETY_YELLOW, 0.4, metal=0.3),
        box("davit-arm", [(post_x + TX) / 2, 1.71, HEAD_Z - 0.55], [post_x - TX + 0.04, 0.07, 0.07],
            SAFETY_YELLOW, 0.4, metal=0.3),
        box("davit-winch", [post_x, 1.0, HEAD_Z - 0.66], [0.16, 0.2, 0.14], DARK, 0.4, metal=0.5),
        cyl("davit-line", [TX, 1.33, HEAD_Z - 0.55], [0.012, 0.76, 0.012], [0.9, 0.75, 0.1], smooth=0.3),
        box("blower", [1.35, 0, -0.35], [0.5, 0.5, 0.45], SAFETY_YELLOW, 0.4, metal=0.3),
        cyl("duct", [0.3, 0.42, HEAD_Z - 0.45], [1.85, 0.22, 0.22], [0.95, 0.8, 0.15], "x", 0.3),
        cyl("duct-elbow", [TX + 0.3, 0.7, HEAD_Z - 0.45], [0.22, 0.55, 0.22], [0.95, 0.8, 0.15], "y", 0.3),
    ]


def stool() -> list:
    """The step stool by the manway: "the ladder is right there"."""
    x, z = TX - 0.7, HEAD_Z - 0.6
    b = [box("stool-top", [x, 0.62, z], [0.45, 0.04, 0.34], [0.75, 0.75, 0.77], 0.4, metal=0.6)]
    for i, (dx, dz) in enumerate([(-0.19, -0.14), (0.19, -0.14), (-0.19, 0.14), (0.19, 0.14)]):
        b.append(box(f"stool-leg-{i}", [x + dx, 0, z + dz], [0.03, 0.62, 0.03], [0.75, 0.75, 0.77], 0.4, metal=0.6))
    b.append(box("stool-step", [x, 0.3, z - 0.1], [0.4, 0.03, 0.16], [0.75, 0.75, 0.77], 0.4, metal=0.6))
    return b


def generator(p: str, x: float, z: float, rot: float) -> list:
    """A small gas generator, running: its exhaust stack glows a dull orange."""
    return [
        box(f"{p}-frame", [x, 0, z], [0.78, 0.58, 0.5], GEN_YELLOW, 0.4, metal=0.3, rotY=rot),
        box(f"{p}-engine", [x, 0.58, z], [0.5, 0.12, 0.34], DARK, 0.4, metal=0.5, rotY=rot),
        cyl(f"{p}-exhaust", [x + 0.3, 0.68, z], [0.06, 0.2, 0.06], [0.3, 0.2, 0.15], smooth=0.5,
            metal=0.8, glow=[1.0, 0.35, 0.1, 0.6]),
    ]


def pit() -> tuple[list, list]:
    """An open floor pit near the bay door with no sign on it."""
    px, pz = 2.7, -0.6
    b = [
        box("pit-rim-n", [px, 0, pz + 0.47], [1.0, 0.03, 0.05], STEEL, 0.4, metal=0.6),
        box("pit-rim-s", [px, 0, pz - 0.47], [1.0, 0.03, 0.05], STEEL, 0.4, metal=0.6),
        box("pit-rim-e", [px + 0.47, 0, pz], [0.05, 0.03, 1.0], STEEL, 0.4, metal=0.6),
        box("pit-rim-w", [px - 0.47, 0, pz], [0.05, 0.03, 1.0], STEEL, 0.4, metal=0.6),
        box("pit-cover", [px + 0.95, 0, pz], [0.04, 0.9, 0.9], [0.45, 0.46, 0.47], 0.35, metal=0.7, rotZ=-14),
    ]
    d = [{"id": "pit-dark", "tex": "tank-pit-dark", "pos": [px, 0.004, pz], "rotY": 0, "size": [0.92, 0.92],
          "floor": True}]
    # The barricade that goes up on the right call: four posts and a taped rope.
    for i, (dx, dz) in enumerate([(-0.75, -0.75), (0.75, -0.75), (0.75, 0.75), (-0.75, 0.75)]):
        b.append(box(f"pit-post-{i}", [px + dx, 0, pz + dz], [0.06, 1.0, 0.06], [0.95, 0.4, 0.05], 0.4))
        b.append(box(f"pit-base-{i}", [px + dx, 0, pz + dz], [0.3, 0.05, 0.3], DARK, 0.4))
    # Tape as thin boxes rather than decals, so it shows from both sides.
    for i, (cx, cz, rot) in enumerate([(0, -0.75, 0), (0.75, 0, 90), (0, 0.75, 0), (-0.75, 0, 90)]):
        b.append(box(f"pit-tape-{i}", [px + cx, 0.88, pz + cz], [1.5, 0.07, 0.012], [0.98, 0.8, 0.05], 0.3, rotY=rot))
    return b, d


def people() -> list:
    """Photo cut-outs (ElevenLabs stills, background removed). pos is each picture's centre."""
    def person(id_, tex, x, z, w, h, rot=180):
        return {"id": id_, "tex": tex, "pos": [x, h / 2, z], "rotY": rot, "size": [w, h], "cutout": True}
    return [
        person("luis", "tank-luis", 0.45, -0.5, 0.85, 1.7, 196),
        person("jordan", "tank-jordan", -1.95, -0.45, 0.6, 1.66, 172),
        person("dana", "tank-dana", 0.05, -0.75, 0.66, 1.66, 188),
        # Mike's photo faces right, so he stands left of the manway leaning toward it.
        person("mike", "tank-mike", TX - 0.72, HEAD_Z - 0.75, 1.05, 1.45),
        # The entrant who went in alone, seen through the manway, down on the tank floor.
        {"id": "down", "tex": "tank-down", "pos": [TX + 0.02, MANWAY_Y - 0.15, HEAD_Z - 0.37],
         "rotY": 180, "size": [0.58, 0.17], "cutout": True},
    ]


# What each beat shows. Everything listed in VARIABLE starts hidden (reset hides it again).
KIT = ["davit-post", "davit-base", "davit-arm", "davit-winch", "davit-line", "blower", "duct", "duct-elbow"]
GEN_NEAR = ["gen-near-frame", "gen-near-engine", "gen-near-exhaust"]
GEN_FAR = ["gen-far-frame", "gen-far-engine", "gen-far-exhaust"]
STOOL = ["stool-top", "stool-step"] + [f"stool-leg-{i}" for i in range(4)]
BARRICADE = [f"pit-post-{i}" for i in range(4)] + [f"pit-base-{i}" for i in range(4)] + [f"pit-tape-{i}" for i in range(4)]
PEOPLE = ["luis", "jordan", "dana", "mike", "down"]
VARIABLE = KIT + GEN_NEAR + GEN_FAR + STOOL + BARRICADE + PEOPLE + ["wrench", "beacon-on"]

BEATS = {
    "reset": {"hide": VARIABLE, "stand": "bay"},
    # t1: a wrench slides off the manway lip into the tank; the stool is right there.
    "t1-setup": {"show": ["wrench", "jordan"] + STOOL + KIT},
    "t1-a": {"hide": ["wrench"]},
    "t1-done": {"show": ["dana"]},
    # t2: someone is down inside; no one is at the manway yet.
    "t2-setup": {"show": STOOL},
    "t2-a": {"show": ["down"]},
    "t2-done": {"show": ["beacon-on", "luis"]},
    # t3: Mike from the next line wanders over and leans in "just to look".
    "t3-setup": {"show": KIT},
    "t3-a": {"show": ["mike"]},
    "t3-done": {"hide": ["mike"]},
    # t4: Luis is attending; the entrant goes down and Luis wants you to cover so he can go in.
    "t4-setup": {"show": KIT + ["luis"]},
    "t4-a": {"show": ["down"]},
    "t4-done": {"show": ["beacon-on"]},
    # t5: someone parks a running generator right by the manway, with the blower nearby.
    "t5-setup": {"show": KIT + ["luis"]},
    "t5-a": {"show": GEN_NEAR},
    "t5-done": {"hide": GEN_NEAR, "show": GEN_FAR},
    # t6: Dana takes one quick reading, then Jordan steps up to go in.
    "t6-setup": {"show": KIT + ["luis", "dana"]},
    "t6-a": {"show": ["jordan"]},
    "t6-done": {"hide": ["jordan"]},
    # t7: the crew is ready to go in with no davit, no line, no rescue set up.
    "t7-setup": {"show": ["blower", "duct", "duct-elbow", "luis", "dana"]},
    "t7-a": {"show": ["jordan"]},
    "t7-done": {"show": ["davit-post", "davit-base", "davit-arm", "davit-winch", "davit-line"]},
    # t8: an open pit by the door, no sign on it.
    "t8-setup": {"stand": "pit"},
    "t8-done": {"show": BARRICADE},
    # t9: everything is right: kit in place, attendant at the manway, supervisor there.
    "t9-setup": {"show": KIT + ["luis", "dana", "jordan"]},
}

STANDS = [
    {"id": "bay", "label": "Tank 4", "pos": [-0.35, 1.62, -2.75], "yaw": 2, "pitch": 9},
    {"id": "pit", "label": "Pit", "pos": [1.2, 1.62, -2.6], "yaw": 38, "pitch": 30},
]


def main() -> None:
    boxes, decals = tank()
    boxes += entry_kit() + stool() + generator("gen-near", -0.15, -0.7, 10) + generator("gen-far", 3.7, 2.9, 0)
    boxes += [
        box("wrench", [TX + 0.1, MANWAY_Y - 0.36, HEAD_Z - 0.42], [0.24, 0.02, 0.04], STEEL, 0.6, metal=0.9, rotY=20),
        # The rescue-call beacon on the back wall: it lights when rescue has been called.
        box("beacon-plate", [0.95, 2.2, 3.73], [0.2, 0.2, 0.04], DARK, 0.4),
        cyl("beacon-off", [0.95, 2.37, 3.66], [0.12, 0.15, 0.12], [0.45, 0.28, 0.1], smooth=0.6),
        cyl("beacon-on", [0.95, 2.37, 3.66], [0.13, 0.16, 0.13], AMBER, smooth=0.6, glow=[1.0, 0.5, 0.05, 4.0]),
    ]
    pit_boxes, pit_decals = pit()
    boxes += pit_boxes
    decals += pit_decals + people() + [
        {"id": "banner", "tex": "banner-trainovations", "pos": [2.4, 2.8, 3.725], "rotY": 180, "size": [2.1, 0.56]},
    ]
    props = [
        {"id": f"tube-{i}", "model": "mounted_fluorescent_lights", "pos": [x, 3.55, z], "rotY": 0,
         "hang": True, "emissive": [0.95, 1.0, 0.98, 2.0]}
        for i, (x, z) in enumerate([(-2.2, -1.2), (1.2, -1.2), (-2.2, 2.0), (1.2, 2.0)])
    ]
    lights = [{"pos": [x, 3.35, z], "intensity": 3.0, "range": 7.5, "color": [1.0, 0.97, 0.92]}
              for x, z in [(-2.2, -1.2), (1.2, -1.2), (-2.2, 2.0), (1.2, 2.0)]]
    data = {
        "about": (
            "Tank bay, Tank 4 (Forge Manufacturing L13 Tank Watch, a 3D shift call). Written by "
            "Tools~/hazcom3d/tank_bay.py: edit that and re-run, not this file. Unity coordinates in meters: "
            f"x right, y up, z forward from the door. Beat ids match the game file ({GAME}); each beat "
            "starts from `reset`, then `<beat>-setup`."
        ),
        "scene": "TankBay",
        "room": {"size": [9, 3.6, 7.5], "floor": "concrete_floor_worn_001", "walls": "concrete_wall_004",
                 "floorTile": 2.0, "wallTile": 2.5, "hdri": "empty_warehouse_01"},
        "materials": {},
        "props": props,
        "boxes": boxes,
        "decals": decals,
        "lights": lights,
        "stands": STANDS,
        "spots": [],
        "hidden": VARIABLE,
        "beats": BEATS,
    }
    ids = [o["id"] for k in ("boxes", "props", "decals") for o in data[k]]
    assert len(ids) == len(set(ids)), "duplicate ids"
    for name, beat in BEATS.items():
        missing = [i for k in ("show", "hide") for i in beat.get(k, []) if i not in ids]
        assert not missing, f"beat {name} names {missing}"
    (OUT / "tank-bay.layout.json").write_text(json.dumps(data, indent=2) + "\n")
    print("wrote tank-bay", len(boxes), "boxes,", len(decals), "decals")


if __name__ == "__main__":
    main()
