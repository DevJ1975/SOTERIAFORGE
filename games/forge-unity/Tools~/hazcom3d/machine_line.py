#!/usr/bin/env python3
"""Write the three versions of the Guard Check machine line (Forge Manufacturing Lesson 8).

Guard Check is a hazard hunt in a 3D room: a pre-shift walk down a small machine line,
tagging what would hurt someone and leaving what's fine. Retakes shouldn't be a memory
test, so the room comes in three versions with the same eight machines in different
places along the walls. The spot ids (and so the game file and the scoring) are the same
in every version; only where each machine stands changes. The game picks a version from
the run's seed (config.sceneVariants in the view, see ForgeGameRouter).

Poly Haven has no scans of bench grinders, belt drives, presses or guard doors, so those
are built from plain boxes and cylinders (HazcomScenes.Box), sized from the real things:
an 8-inch grinder wheel, a 1/8-inch work rest gap, a 1/4-inch tongue guard gap. The gaps
are the lesson, so they are modelled to the millimetre and the close-ups sit near enough
to see them. Each machine is described once, facing +z with its footprint centred on the
origin, then placed in a slot on a wall (turned to face the room).

Run from games/forge-unity:   python3 "Tools~/hazcom3d/machine_line.py"
Writes Assets/ForgeGames/Hazcom3D/machine-line{,-b,-c}.layout.json, then check them with
the three.js preview (Tools~/hazcom3d/preview/render.mjs layout=machine-line ...).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "Assets" / "ForgeGames" / "Hazcom3D"
GAME = "backend/data/library/general-industry/machine_guarding/games/guardcheck.game.json"

# Colours (linear-ish RGB, as the other layouts use).
MACHINE_GREEN = [0.24, 0.4, 0.32]
MACHINE_BLUE = [0.22, 0.32, 0.45]
MACHINE_GRAY = [0.42, 0.44, 0.45]
STEEL = [0.62, 0.63, 0.64]
DARK = [0.08, 0.08, 0.09]
WHEEL = [0.5, 0.49, 0.46]
SAFETY_YELLOW = [0.95, 0.75, 0.06]
SAFETY_ORANGE = [0.95, 0.38, 0.06]
GAUGE_ORANGE = [1.0, 0.45, 0.05]
SHIELD = [0.72, 0.82, 0.88]
POLY = [0.3, 0.33, 0.35]  # tinted polycarbonate on the guard door
GO_GREEN = [0.1, 1.0, 0.25]


# --------------------------------------------------------------------------- helpers

def box(id_, pos, size, color, smooth=0.35, **kw):
    """A box (or with shape="cylinder", a cylinder). pos is the middle of its bottom."""
    return {"id": id_, "pos": [round(v, 4) for v in pos], "size": [round(v, 4) for v in size],
            "color": color, "smooth": smooth, **kw}


def cyl(id_, center, size, color, axis="y", smooth=0.35, **kw):
    """A cylinder given by its centre (easier for wheels and pulleys than its bottom)."""
    x, y, z = center
    return box(id_, [x, y - size[1] / 2, z], size, color, smooth, shape="cylinder", axis=axis, **kw)


def strand(id_, a, b, z, thick=0.012, width=0.03, color=DARK):
    """A straight run of belt or chain from point a to point b (x, y) on the plane z."""
    (x1, y1), (x2, y2) = a, b
    length = math.hypot(x2 - x1, y2 - y1)
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
    return box(id_, [cx, cy - thick / 2, z], [length, thick, width], color, 0.2, rotZ=round(angle, 2))


def turn(x, z, deg):
    """Unity's turn about y: +z turned by +90 degrees points at +x."""
    r = math.radians(deg)
    return x * math.cos(r) + z * math.sin(r), -x * math.sin(r) + z * math.cos(r)


# --------------------------------------------------------------------------- machines
# Each returns {"boxes": [...], "props": [...], "decals": [...]} in its own frame:
# front (where the operator stands) toward +z, footprint centred on the origin, floor y 0.

def grinder(p: str, rest: tuple[float, float], tongue: tuple[float, float]) -> dict:
    """A pedestal bench grinder with 8-inch wheels. rest and tongue are the gaps in metres
    for the (left, right) wheel: 0.003 is a 1/8-inch work rest gap (the most allowed), 0.006
    a 1/4-inch tongue guard gap (the most allowed). An orange go/no-go card sits in each
    work rest gap: 1/8 inch thick, so on a rest set right it fills the gap and on a rest set
    too far you see daylight around it."""
    cy = 0.965  # spindle height
    r = 0.1  # wheel radius (8 inches across)
    b = [
        box(f"{p}-base", [0, 0, 0], [0.42, 0.03, 0.42], MACHINE_GREEN, 0.3, metal=0.2),
        cyl(f"{p}-column", [0, 0.46, 0], [0.09, 0.86, 0.09], MACHINE_GREEN, metal=0.2),
        box(f"{p}-plate", [0, 0.87, 0], [0.22, 0.02, 0.17], MACHINE_GREEN, metal=0.2),
        cyl(f"{p}-motor", [0, cy, 0], [0.24, 0.15, 0.15], MACHINE_GREEN, "x", 0.45, metal=0.3),
        cyl(f"{p}-shaft", [0, cy, 0], [0.46, 0.02, 0.02], STEEL, "x", 0.6, metal=0.9),
        box(f"{p}-switch", [0, 0.9, 0.075], [0.05, 0.04, 0.02], DARK),
    ]
    for side, sx in (("l", -1), ("r", 1)):
        x = sx * 0.21
        i = 0 if side == "l" else 1
        rest_gap, tongue_gap = rest[i], tongue[i]
        b += [
            cyl(f"{p}-wheel-{side}", [x, cy, 0], [0.025, 2 * r, 2 * r], WHEEL, "x", 0.08),
            # The wheel guard: a round cover on the outer side and a band round the top and
            # back, open at the front where you grind.
            cyl(f"{p}-cover-{side}", [x + sx * 0.03, cy, -0.01], [0.008, 0.235, 0.235], MACHINE_GREEN, "x", 0.4, metal=0.2),
            box(f"{p}-cap-{side}", [x + sx * 0.003, cy + r + 0.008, -0.06], [0.055, 0.012, 0.11], MACHINE_GREEN, 0.4, metal=0.2),
            box(f"{p}-band-{side}", [x + sx * 0.003, cy - r - 0.01, -r - 0.012], [0.055, 2 * r + 0.03, 0.012], MACHINE_GREEN, 0.4, metal=0.2),
        ]
        # Tongue guard: the adjustable plate at the top front of the housing opening.
        # Its lower edge sits tongue_gap above the wheel where it hangs (z 0.045).
        edge = cy + math.sqrt(r * r - 0.045 * 0.045) + tongue_gap
        b.append(box(f"{p}-tongue-{side}", [x, edge, 0.045], [0.05, 0.032, 0.008], MACHINE_GREEN, 0.4, metal=0.3))
        # Work rest: a flat steel rest at spindle height in front of the wheel.
        depth = 0.05
        front = r + rest_gap  # wheel face to the rest's back edge
        b += [
            box(f"{p}-rest-{side}", [x, cy - 0.012, front + depth / 2], [0.06, 0.012, depth], STEEL, 0.45, metal=0.8),
            box(f"{p}-bracket-{side}", [x, cy - 0.07, front + depth - 0.012], [0.018, 0.06, 0.02], STEEL, 0.4, metal=0.8),
            # The go/no-go card, 1/8 inch thick, dropped into the gap. On a rest set right
            # it stands snug against the wheel; in a wide gap it falls in and leans.
            box(f"{p}-card-{side}", [x, cy - (0.006 if rest_gap > 0.004 else 0.001), r + min(rest_gap, 0.012) / 2],
                [0.035, 0.03, 0.003], GAUGE_ORANGE, 0.3, rotX=(-28 if rest_gap > 0.004 else 0)),
            # Eye shield, tilted down toward the operator.
            box(f"{p}-shield-{side}", [x, cy + r + 0.045, 0.07], [0.075, 0.004, 0.065], SHIELD, 0.9, rotX=25),
            box(f"{p}-shield-arm-{side}", [x + sx * 0.03, cy + r + 0.02, 0.03], [0.008, 0.05, 0.008], STEEL, metal=0.8),
        ]
    return {"boxes": b, "props": [], "decals": []}


def belt_drive(p: str) -> dict:
    """A mixer drive: motor, V-belt and pulleys at hand height, with its fixed belt guard
    taken off and leaning on the wall behind. In-running belt and pulleys, fully open."""
    z = 0.3  # plane of the pulleys, just proud of the body's front
    c1, r1 = (-0.3, 0.68), 0.06
    c2, r2 = (0.2, 0.95), 0.14
    dx, dy = c2[0] - c1[0], c2[1] - c1[1]
    d = math.hypot(dx, dy)
    nx, ny = -dy / d, dx / d  # perpendicular to the centre line
    top = ((c1[0] + r1 * nx, c1[1] + r1 * ny), (c2[0] + r2 * nx, c2[1] + r2 * ny))
    bot = ((c1[0] - r1 * nx, c1[1] - r1 * ny), (c2[0] - r2 * nx, c2[1] - r2 * ny))
    b = [
        box(f"{p}-body", [-0.15, 0, -0.1], [0.9, 0.55, 0.7], MACHINE_BLUE, 0.4, metal=0.3),
        cyl(f"{p}-motor", [-0.3, 0.68, 0.0], [0.4, 0.26, 0.26], MACHINE_BLUE, "x", 0.45, metal=0.3),
        box(f"{p}-gearbox", [0.2, 0.55, -0.12], [0.3, 0.5, 0.46], MACHINE_GRAY, 0.4, metal=0.3),
        cyl(f"{p}-motor-shaft", [c1[0], c1[1], 0.2], [0.025, 0.025, 0.2], STEEL, "z", 0.6, metal=0.9),
        cyl(f"{p}-drive-shaft", [c2[0], c2[1], 0.2], [0.035, 0.035, 0.2], STEEL, "z", 0.6, metal=0.9),
        cyl(f"{p}-pulley-small", [c1[0], c1[1], z], [2 * r1, 2 * r1, 0.045], STEEL, "z", 0.5, metal=0.85),
        cyl(f"{p}-pulley-big", [c2[0], c2[1], z], [2 * r2, 2 * r2, 0.045], STEEL, "z", 0.5, metal=0.85),
        strand(f"{p}-belt-top", *top, z - 0.015),
        strand(f"{p}-belt-bottom", *bot, z - 0.015),
        # Empty guard brackets on the body: where the guard bolts on.
        box(f"{p}-bracket-a", [-0.5, 0.5, 0.25], [0.04, 0.05, 0.06], MACHINE_GRAY, metal=0.5),
        box(f"{p}-bracket-b", [0.37, 1.07, 0.18], [0.04, 0.05, 0.06], MACHINE_GRAY, metal=0.5),
        # The guard itself, orange sheet steel, leaning on the wall behind.
        box(f"{p}-guard", [0.62, 0.0, -0.42], [0.56, 0.78, 0.09], SAFETY_ORANGE, 0.35, rotX=-9, metal=0.2),
        box(f"{p}-run-lamp", [-0.45, 0.55, 0.2], [0.04, 0.04, 0.04], GO_GREEN, 0.6, glow=[0.1, 1.0, 0.25, 2.0]),
    ]
    props = [{"id": f"{p}-disconnect", "model": "power_box_01", "pos": [-0.45, 1.05, -0.52], "rotY": 0}]
    decals = [{"id": f"{p}-guard-art", "tex": "mg-belt-guard", "pos": [0.62, 0.38, -0.371], "rotY": 0,
               "size": [0.5, 0.7]}]
    return {"boxes": b, "props": props, "decals": decals}


def drill_press(p: str) -> dict:
    """A bench drill press on a steel stand with an operator at it: work gloves on, a
    sleeve cuff hanging open, hand near the turning chuck (the cut-out photo)."""
    b = [box(f"{p}-stand", [0, 0, -0.12], [0.62, 0.78, 0.55], MACHINE_GRAY, 0.35, metal=0.4)]
    # The scan's chuck already faces +z (the aisle) unturned, so it needs no turn. Checked
    # in the three.js preview with all four quarter turns side by side.
    props = [{"id": f"{p}-press", "model": "drill_press_01", "pos": [0, 0.78, -0.15], "rotY": 0, "scale": 1.0}]
    # The operator photo reaches toward the left of the picture, so she stands on the
    # machine's -x side (screen right once the slot faces the aisle) with her gloved hand
    # out toward the chuck.
    decals = [{"id": f"{p}-operator", "tex": "mg-operator-gloves", "pos": [-0.42, 0.83, 0.28], "rotY": 0,
               "size": [0.7, 1.65], "cutout": True}]
    return {"boxes": b, "props": props, "decals": decals}


def air_bench(p: str) -> dict:
    """A work bench with a shop-air drop: regulator on the wall with its gauge in the red
    (line pressure), and a plain open-tip blow gun on the bench (no reducing tip)."""
    b = [
        box(f"{p}-top", [0, 0.85, -0.05], [1.3, 0.05, 0.65], [0.36, 0.27, 0.18], 0.25),
        box(f"{p}-shelf", [0, 0.18, -0.05], [1.24, 0.03, 0.6], MACHINE_GRAY, 0.3, metal=0.4),
    ]
    for i, (lx, lz) in enumerate([(-0.6, -0.33), (0.6, -0.33), (-0.6, 0.23), (0.6, 0.23)]):
        b.append(box(f"{p}-leg-{i}", [lx, 0, lz], [0.05, 0.85, 0.05], MACHINE_GRAY, 0.3, metal=0.5))
    b += [
        box(f"{p}-air-plate", [0.42, 1.08, -0.57], [0.22, 0.34, 0.025], MACHINE_GRAY, 0.3, metal=0.5),
        cyl(f"{p}-pipe", [0.42, 1.75, -0.53], [0.03, 1.1, 0.03], [0.1, 0.32, 0.6], smooth=0.5, metal=0.5),
        cyl(f"{p}-regulator", [0.42, 1.2, -0.52], [0.065, 0.12, 0.065], STEEL, smooth=0.5, metal=0.8),
        cyl(f"{p}-gauge", [0.42, 1.34, -0.525], [0.1, 0.1, 0.035], DARK, "z", 0.6, metal=0.6),
        cyl(f"{p}-hose-down", [0.42, 0.98, -0.52], [0.022, 0.24, 0.022], [0.75, 0.15, 0.1], smooth=0.4),
        cyl(f"{p}-hose-run", [0.22, 0.89, -0.4], [0.4, 0.022, 0.022], [0.75, 0.15, 0.1], "x", 0.4),
        # The blow gun lying on the bench: handle, body and a plain straight brass tip.
        box(f"{p}-gun-handle", [0.05, 0.875, 0.12], [0.035, 0.03, 0.11], [0.15, 0.15, 0.17], 0.4),
        box(f"{p}-gun-body", [0.09, 0.875, 0.06], [0.08, 0.035, 0.035], [0.15, 0.15, 0.17], 0.4),
        cyl(f"{p}-gun-tip", [0.19, 0.893, 0.06], [0.13, 0.012, 0.012], [0.85, 0.65, 0.25], "x", 0.7, metal=0.9),
        # Chips on the bench next to the vise (what the gun is about to blow off).
        box(f"{p}-chips", [-0.2, 0.875, 0.05], [0.16, 0.006, 0.1], [0.7, 0.7, 0.72], 0.7, metal=0.9),
    ]
    props = [
        {"id": f"{p}-vise", "model": "bench_vice_01", "pos": [-0.42, 0.875, 0.05], "rotY": 0},
        {"id": f"{p}-toolbox", "model": "metal_toolbox", "pos": [-0.05, 0.875, -0.22], "rotY": 10},
    ]
    decals = [
        {"id": f"{p}-gauge-face", "tex": "mg-gauge-red", "pos": [0.42, 1.39, -0.506], "rotY": 0, "size": [0.088, 0.088]},
        {"id": f"{p}-air-sign", "tex": "mg-shop-air", "pos": [0.42, 1.6, -0.555], "rotY": 0, "size": [0.24, 0.12]},
    ]
    return {"boxes": b, "props": props, "decals": decals}


def interlock_cell(p: str) -> dict:
    """A case sealer in a wire-mesh guard cell. Its front door has an interlock that should
    stop the machine when the door opens; here the door stands open, a spare actuator key
    is jammed in the switch and zip-tied there, and the run lamp is green."""
    b = [
        box(f"{p}-base", [0, 0, -0.05], [1.2, 0.8, 0.85], MACHINE_GRAY, 0.35, metal=0.4),
        box(f"{p}-head", [0, 1.2, -0.15], [0.7, 0.25, 0.45], MACHINE_BLUE, 0.4, metal=0.3),
        box(f"{p}-head-post", [0, 0.8, -0.32], [0.14, 0.4, 0.14], MACHINE_BLUE, 0.4, metal=0.3),
        box(f"{p}-roller-bed", [0, 0.8, -0.05], [1.1, 0.04, 0.6], STEEL, 0.5, metal=0.8),
        box(f"{p}-carton", [-0.1, 0.84, -0.05], [0.4, 0.28, 0.32], [0.62, 0.46, 0.3], 0.2),
        box(f"{p}-top", [0, 1.9, -0.04], [1.2, 0.03, 0.9], SAFETY_YELLOW, 0.4, metal=0.3),
        box(f"{p}-run-lamp", [0.4, 1.93, -0.3], [0.05, 0.05, 0.05], GO_GREEN, 0.6, glow=[0.1, 1.0, 0.25, 2.0]),
    ]
    for i, (px, pz) in enumerate([(-0.58, -0.47), (0.58, -0.47), (-0.58, 0.4), (0.58, 0.4)]):
        b.append(box(f"{p}-post-{i}", [px, 0.8, pz], [0.05, 1.1, 0.05], SAFETY_YELLOW, 0.4, metal=0.3))
    decals = [
        {"id": f"{p}-mesh-back", "tex": "mg-wire-mesh", "pos": [0, 1.35, -0.465], "rotY": 0, "size": [1.12, 1.08], "cutout": True},
        {"id": f"{p}-mesh-left", "tex": "mg-wire-mesh", "pos": [-0.6, 1.35, -0.035], "rotY": -90, "size": [0.84, 1.08], "cutout": True},
        {"id": f"{p}-mesh-right", "tex": "mg-wire-mesh", "pos": [0.6, 1.35, -0.035], "rotY": 90, "size": [0.84, 1.08], "cutout": True},
    ]
    # The door, hinged on the left front post and swung 35 degrees open toward the room.
    # Its parts are laid out flat (u along the door from the hinge, v up), then turned.
    hinge_x, hinge_z, width, ang = -0.58, 0.43, 1.12, -35
    def on_door(u, z=0.0):
        dx, dz = turn(u, z, ang)
        return hinge_x + dx, hinge_z + dz
    for part, u, y, size in [
        ("door-top", width / 2, 1.85, [width, 0.035, 0.03]),
        ("door-bottom", width / 2, 0.82, [width, 0.035, 0.03]),
        ("door-hinge-side", 0.0175, 0.82, [0.035, 1.065, 0.03]),
        ("door-latch-side", width - 0.0175, 0.82, [0.035, 1.065, 0.03]),
        ("door-actuator", width - 0.05, 1.37, [0.05, 0.03, 0.04]),
    ]:
        x, z = on_door(u)
        b.append(box(f"{p}-{part}", [x, y, z], size, SAFETY_YELLOW if part != "door-actuator" else DARK, 0.4,
                     rotY=ang, metal=0.3))
    mx, mz = on_door(width / 2, 0.016)
    sx_, sz_ = on_door(width / 2 + 0.2, 0.02)
    decals += [
        {"id": f"{p}-door", "tex": "mg-wire-mesh", "pos": [round(mx, 4), 1.35, round(mz, 4)], "rotY": ang,
         "size": [width - 0.06, 1.0], "cutout": True},
        {"id": f"{p}-door-sticker", "tex": "mg-interlock-sticker", "pos": [round(sx_, 4), 1.62, round(sz_, 4)],
         "rotY": ang, "size": [0.26, 0.14]},
    ]
    b += [
        # The interlock switch on the right post, with a spare key jammed in and tied.
        box(f"{p}-switch", [0.555, 1.3, 0.43], [0.045, 0.11, 0.045], SAFETY_YELLOW, 0.5),
        box(f"{p}-switch-head", [0.555, 1.41, 0.43], [0.045, 0.03, 0.045], DARK, 0.5),
        box(f"{p}-cheat-key", [0.555, 1.375, 0.462], [0.02, 0.045, 0.025], [0.85, 0.1, 0.1], 0.5),
        box(f"{p}-zip-tie", [0.555, 1.385, 0.432], [0.062, 0.008, 0.07], [0.95, 0.95, 0.93], 0.4),
        box(f"{p}-zip-tie-tail", [0.59, 1.36, 0.47], [0.006, 0.04, 0.006], [0.95, 0.95, 0.93], 0.4),
    ]
    return {"boxes": b, "props": [], "decals": decals}


def light_curtain_press(p: str) -> dict:
    """A small punch press guarded by a light curtain: both posts lined up, beams on
    (green strips), the status lamp green, the side door shut with its interlock untied."""
    b = [
        box(f"{p}-base", [0, 0, -0.1], [1.0, 0.85, 0.8], MACHINE_BLUE, 0.4, metal=0.3),
        box(f"{p}-column", [0, 0.85, -0.38], [0.6, 1.0, 0.22], MACHINE_BLUE, 0.4, metal=0.3),
        box(f"{p}-head", [0, 1.55, -0.3], [0.6, 0.38, 0.5], MACHINE_BLUE, 0.4, metal=0.3),
        box(f"{p}-ram", [0, 1.27, -0.18], [0.24, 0.28, 0.24], STEEL, 0.5, metal=0.8),
        box(f"{p}-die", [0, 0.85, -0.12], [0.46, 0.08, 0.36], STEEL, 0.5, metal=0.8),
        box(f"{p}-side-door", [0.505, 0.85, -0.12], [0.012, 0.7, 0.5], POLY, 0.85),
        box(f"{p}-side-switch", [0.52, 1.2, 0.16], [0.04, 0.1, 0.04], SAFETY_YELLOW, 0.5),
        box(f"{p}-status", [0.22, 1.93, -0.3], [0.07, 0.09, 0.07], GO_GREEN, 0.6, shape="cylinder",
            glow=[0.1, 1.0, 0.25, 2.5]),
    ]
    for side, sx in (("l", -1), ("r", 1)):
        b += [
            box(f"{p}-curtain-{side}", [sx * 0.42, 0.88, 0.24], [0.045, 0.72, 0.045], DARK, 0.5),
            box(f"{p}-beam-{side}", [sx * 0.396, 0.92, 0.24], [0.006, 0.64, 0.02], GO_GREEN, 0.7,
                glow=[0.1, 1.0, 0.3, 1.6]),
        ]
    return {"boxes": b, "props": [], "decals": []}


def chain_conveyor(p: str) -> dict:
    """A roller conveyor whose chain drive is behind a fixed guard that has had a hard
    life: dented, scuffed, paint worn through, but bolted on at all four corners and still
    covering the chain and sprockets. The decoy: ugly isn't unsafe."""
    b = [
        box(f"{p}-bed", [0, 0.7, 0], [1.3, 0.1, 0.5], MACHINE_GRAY, 0.35, metal=0.5),
        box(f"{p}-belt", [0, 0.8, 0], [1.26, 0.01, 0.44], [0.1, 0.1, 0.1], 0.2),
        box(f"{p}-gearbox", [0.45, 0.18, -0.02], [0.25, 0.25, 0.25], MACHINE_BLUE, 0.4, metal=0.3),
        cyl(f"{p}-motor", [0.2, 0.3, -0.02], [0.3, 0.2, 0.2], MACHINE_BLUE, "x", 0.4, metal=0.3),
        box(f"{p}-guard", [0.55, 0.22, 0.27], [0.22, 0.52, 0.06], SAFETY_YELLOW, 0.3, metal=0.2),
    ]
    for i, (lx, lz) in enumerate([(-0.6, -0.2), (0.6, -0.2), (-0.6, 0.2), (0.6, 0.2)]):
        b.append(box(f"{p}-leg-{i}", [lx, 0, lz], [0.05, 0.7, 0.05], MACHINE_GRAY, 0.3, metal=0.5))
    for i, (bx, by) in enumerate([(0.46, 0.26), (0.64, 0.26), (0.46, 0.7), (0.64, 0.7)]):
        b.append(cyl(f"{p}-bolt-{i}", [bx, by, 0.305], [0.02, 0.02, 0.014], DARK, "z", 0.5, metal=0.8))
    props = [
        {"id": f"{p}-carton-a", "model": "cardboard_box_01", "pos": [-0.35, 0.81, 0], "rotY": 90, "scale": 0.7},
        {"id": f"{p}-carton-b", "model": "cardboard_box_01", "pos": [0.1, 0.81, 0.02], "rotY": 85, "scale": 0.7},
    ]
    decals = [{"id": f"{p}-guard-art", "tex": "mg-guard-scuffed", "pos": [0.55, 0.48, 0.301], "rotY": 0,
               "size": [0.21, 0.5]}]
    return {"boxes": b, "props": props, "decals": decals}


# The two grinders. They look the same on purpose: the gaps are the difference.
MACHINES = {
    # Left wheel: work rest 1/2 inch out. Right wheel: tongue guard 3/4 inch up.
    "grinder-bad": lambda: grinder("gb", rest=(0.018, 0.003), tongue=(0.006, 0.028)),
    "grinder-ok": lambda: grinder("go", rest=(0.003, 0.003), tongue=(0.006, 0.006)),
    "belt-drive": lambda: belt_drive("bd"),
    "drill-press": lambda: drill_press("dp"),
    "air-bench": lambda: air_bench("ab"),
    "interlock-cell": lambda: interlock_cell("ic"),
    "light-curtain": lambda: light_curtain_press("lc"),
    "chain-conveyor": lambda: chain_conveyor("cv"),
}

# The spots (ids match the game file), the parts of each machine that make them up, the
# close-up distance, and optionally which way to look from (in the machine's own frame):
# the grinder gaps run front to back, so they only show from the side.
SPOTS = [
    ("interlock-bypass", "interlock-cell", ["ic-switch", "ic-switch-head", "ic-cheat-key", "ic-zip-tie", "ic-door-latch-side"], 0.7),
    ("belt-guard-off", "belt-drive", ["bd-pulley-small", "bd-pulley-big", "bd-belt-top", "bd-belt-bottom", "bd-guard"], 1.45),
    ("gloves-at-drill", "drill-press", ["dp-press", "dp-operator"], 1.75),
    ("rest-gap", "grinder-bad", ["gb-rest-l", "gb-card-l", "gb-wheel-l"], 0.34, (-0.35, 1.0)),
    ("tongue-gap", "grinder-bad", ["gb-tongue-r", "gb-cap-r", "gb-wheel-r"], 0.34, (0.35, 1.0)),
    ("air-nozzle", "air-bench", ["ab-gun-tip", "ab-gun-body", "ab-gun-handle", "ab-gauge", "ab-regulator"], 0.75),
    ("grinder-ok", "grinder-ok", ["go-wheel-l", "go-wheel-r", "go-rest-l", "go-rest-r", "go-tongue-l", "go-tongue-r"], 0.6),
    ("light-curtain", "light-curtain", ["lc-curtain-l", "lc-curtain-r", "lc-status", "lc-side-door"], 1.3),
    ("ugly-guard", "chain-conveyor", ["cv-guard", "cv-bolt-0", "cv-bolt-3"], 0.6),
]

# Room 10 x 7 m, 3.4 m high; the door is on the near wall (z -3.5). Slots: where a machine
# stands and which way it faces (rotY), and where the learner stands to see it.
SLOTS = {
    "B1": ([-3.4, 0, 2.9], 180, "back-left"),
    "B2": ([-1.15, 0, 2.9], 180, "back-left"),
    "B3": ([1.15, 0, 2.9], 180, "back-right"),
    "B4": ([3.4, 0, 2.9], 180, "back-right"),
    "L1": ([-4.4, 0, -0.9], 90, "left"),
    "L2": ([-4.4, 0, 1.0], 90, "left"),
    "R1": ([4.4, 0, -0.9], -90, "right"),
    "R2": ([4.4, 0, 1.0], -90, "right"),
}

VERSIONS = {
    "machine-line": ("MachineLine", {
        "B1": "grinder-bad", "B2": "belt-drive", "B3": "drill-press", "B4": "grinder-ok",
        "L1": "air-bench", "L2": "chain-conveyor", "R1": "light-curtain", "R2": "interlock-cell"}),
    "machine-line-b": ("MachineLineB", {
        "B1": "interlock-cell", "B2": "grinder-ok", "B3": "air-bench", "B4": "grinder-bad",
        "L1": "drill-press", "L2": "light-curtain", "R1": "chain-conveyor", "R2": "belt-drive"}),
    "machine-line-c": ("MachineLineC", {
        "B1": "drill-press", "B2": "chain-conveyor", "B3": "grinder-bad", "B4": "interlock-cell",
        "L1": "grinder-ok", "L2": "belt-drive", "R1": "air-bench", "R2": "light-curtain"}),
}

STANDS = [
    {"id": "door", "label": "Doorway", "pos": [0, 1.6, -2.9], "yaw": 0, "pitch": 10},
    {"id": "left", "label": "Left wall", "pos": [-1.3, 1.6, 0.05], "yaw": -82, "pitch": 16},
    {"id": "back-left", "label": "Back left", "pos": [-2.25, 1.6, 0.9], "yaw": -8, "pitch": 20},
    {"id": "back-right", "label": "Back right", "pos": [2.25, 1.6, 0.9], "yaw": 8, "pitch": 20},
    {"id": "right", "label": "Right wall", "pos": [1.3, 1.6, 0.05], "yaw": 82, "pitch": 16},
]


def place(parts: dict, slot) -> dict:
    """Move a machine from its own frame into a slot: turn about y, then shift."""
    (sx, sy, sz), rot, _ = slot
    out = {"boxes": [], "props": [], "decals": []}
    for kind in out:
        for item in parts[kind]:
            o = dict(item)
            x, z = turn(item["pos"][0], item["pos"][2], rot)
            o["pos"] = [round(sx + x, 4), round(sy + item["pos"][1], 4), round(sz + z, 4)]
            o["rotY"] = round(((item.get("rotY", 0) + rot + 180) % 360) - 180, 2)
            if kind == "boxes" and o["rotY"] == 0:
                o.pop("rotY")
            out[kind].append(o)
    return out


def layout(name: str, scene: str, assignment: dict) -> dict:
    boxes, props, decals, spots = [], [], [], []
    slot_of = {machine: slot for slot, machine in assignment.items()}
    for slot, machine in assignment.items():
        placed = place(MACHINES[machine](), SLOTS[slot])
        boxes += placed["boxes"]
        props += placed["props"]
        decals += placed["decals"]
    where = {o["id"]: o for o in boxes + props + decals}
    stands = {st["id"]: st for st in STANDS}
    for spot, machine, parts, close, *view in SPOTS:
        slot = SLOTS[slot_of[machine]]
        entry = {"id": spot, "props": parts, "stand": slot[2], "close": close}
        if view:
            # Swing the close-up from "toward the stand" round to the asked side. Headings
            # are measured like Unity's turn: 0 is +z, 90 is +x.
            vx, vz = turn(*view[0], slot[1])
            first = where[parts[0]]["pos"]
            st = stands[slot[2]]["pos"]
            heading = lambda x, z: math.degrees(math.atan2(x, z))
            angle = heading(vx, vz) - heading(st[0] - first[0], st[2] - first[2])
            entry["angle"] = round(((angle + 180) % 360) - 180, 1)
        spots.append(entry)
    # The room: lights, banner, aisle lines, a sign by the door.
    props += [
        {"id": f"tube-{i}", "model": "mounted_fluorescent_lights", "pos": [x, 3.35, z], "rotY": 0,
         "hang": True, "emissive": [0.95, 1.0, 0.98, 2.0]}
        for i, (x, z) in enumerate([(-2.6, -1.5), (0, -1.5), (2.6, -1.5), (-2.6, 1.6), (0, 1.6), (2.6, 1.6)])
    ]
    decals += [
        {"id": "banner", "tex": "banner-trainovations", "pos": [0, 2.75, 3.475], "rotY": 180, "size": [2.1, 0.56]},
        {"id": "sign-ppe", "tex": "mg-sign-eye", "pos": [4.975, 1.6, -2.3], "rotY": -90, "size": [0.6, 0.32]},
        {"id": "aisle-l", "tex": "mg-floor-stripe", "pos": [-3.55, 0.003, 0.2], "rotY": 0, "size": [0.08, 5.2], "floor": True},
        {"id": "aisle-r", "tex": "mg-floor-stripe", "pos": [3.55, 0.003, 0.2], "rotY": 0, "size": [0.08, 5.2], "floor": True},
        {"id": "aisle-back", "tex": "mg-floor-stripe", "pos": [0, 0.003, 2.15], "rotY": 90, "size": [0.08, 7.0], "floor": True},
    ]
    lights = [
        {"pos": [x, 3.2, z], "intensity": 3.0, "range": 7, "color": [1.0, 0.97, 0.92]}
        for x, z in [(-2.6, -1.5), (0, -1.5), (2.6, -1.5), (-2.6, 1.6), (0, 1.6), (2.6, 1.6)]
    ]
    return {
        "about": (
            f"Machine line, version {scene[-1] if scene[-1] in 'BC' else 'A'} (Forge Manufacturing L8 Guard Check, a "
            "3D hazard hunt). Written by Tools~/hazcom3d/machine_line.py: edit that and re-run, not this file. "
            "Unity coordinates in meters: x right, y up, z forward from the door. Spot ids match the game file "
            f"({GAME}); every version has the same spots on machines in different places."
        ),
        "scene": scene,
        "room": {"size": [10, 3.4, 7], "floor": "concrete_floor_worn_001", "walls": "concrete_wall_004",
                 "floorTile": 2.0, "wallTile": 2.5, "hdri": "empty_warehouse_01"},
        "materials": {},
        "props": props,
        "boxes": boxes,
        "decals": decals,
        "lights": lights,
        "stands": STANDS,
        "spots": spots,
    }


def main() -> None:
    for name, (scene, assignment) in VERSIONS.items():
        assert sorted(assignment.values()) == sorted(MACHINES), name
        data = layout(name, scene, assignment)
        ids = [o["id"] for k in ("boxes", "props", "decals") for o in data[k]]
        assert len(ids) == len(set(ids)), f"{name}: duplicate ids"
        for s in data["spots"]:
            missing = [p for p in s["props"] if p not in ids]
            assert not missing, f"{name}: spot {s['id']} has no {missing}"
        (OUT / f"{name}.layout.json").write_text(json.dumps(data, indent=2) + "\n")
        print("wrote", name, len(data["boxes"]), "boxes,", len(data["props"]), "props")


if __name__ == "__main__":
    main()
