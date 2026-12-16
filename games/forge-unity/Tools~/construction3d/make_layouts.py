#!/usr/bin/env python3
"""Write the Site Walk layout files (construction 3D sims) from readable Python.

Run from games/forge-unity:   python3 "Tools~/construction3d/make_layouts.py"

Why a generator instead of hand-written JSON: a guardrail run is a post every 2.4 m
plus a top rail, a midrail and a toe board, and a scaffold is dozens of tubes. Typing
those coordinates by hand is how a midrail ends up at the wrong height. Here each
piece of kit is one function call with the real dimension in it (42 in top rail,
21 in midrail, 3.5 in toe board), and the JSON the Unity builder reads
(Assets/Editor/HazcomScenes.cs, menu Soteria Forge > Construction 3D > Build Sites)
is the output. Edit this file, re-run it, rebuild the scene. Never edit the JSON.

Coordinates: meters, x right, y up, z forward (north). The deck top is y 0.
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "Assets" / "ForgeGames" / "Construction3D"

IN = 0.0254  # one inch in meters: rail heights are set in inches on site, so we write them that way

STEEL = [0.62, 0.64, 0.66]  # galvanized tube
SAFETY_YELLOW = [0.93, 0.74, 0.08]  # painted guardrail posts and the rated anchor
CONDUIT = [0.72, 0.73, 0.74]


class Layout:
    """Collects props, boxes, tubes, decals, stands and spots for one scene."""

    def __init__(self, scene: str, about: str):
        self.data = {
            "about": about,
            "scene": scene,
            "art": "Construction3D",
            "tone": "site-wind",
            "room": {},
            "props": [],
            "boxes": [],
            "pipes": [],
            "decals": [],
            "lights": [],
            "stands": [],
            "spots": [],
        }

    def prop(self, id, model, pos, rotY=0, scale=None, tilt=None):
        p = {"id": id, "model": model, "pos": list(pos), "rotY": rotY}
        if scale is not None:
            p["scale"] = scale
        if tilt is not None:
            p["tilt"] = tilt
        self.data["props"].append(p)

    def box(self, id, pos, size, color=None, surface=None, group=None, rotY=None, tile=None, smooth=None):
        """pos is the bottom centre of the box (the builder lifts it by half its height)."""
        b = {"id": id, "pos": [round(v, 4) for v in pos], "size": [round(v, 4) for v in size]}
        if color is not None:
            b["color"] = color
        if surface is not None:
            b["surface"] = surface
        if group is not None:
            b["group"] = group
        if rotY is not None:
            b["rotY"] = rotY
        if tile is not None:
            b["tile"] = tile
        if smooth is not None:
            b["smooth"] = smooth
        self.data["boxes"].append(b)

    def pipe(self, frm, to, r=0.024, color=STEEL, group=None, id=None, metal=None):
        t = {"from": [round(v, 4) for v in frm], "to": [round(v, 4) for v in to], "r": r, "color": color}
        if group is not None:
            t["group"] = group
        if id is not None:
            t["id"] = id
        if metal is not None:
            t["metal"] = metal
        self.data["pipes"].append(t)

    def decal(self, id, tex, pos, size, rotY=0, floor=False, cutout=False):
        d = {"id": id, "tex": tex, "pos": [round(v, 4) for v in pos], "rotY": rotY, "size": size}
        if floor:
            d["floor"] = True
        if cutout:
            d["cutout"] = True
        self.data["decals"].append(d)

    def stand(self, id, label, pos, yaw, pitch):
        self.data["stands"].append({"id": id, "label": label, "pos": list(pos), "yaw": yaw, "pitch": pitch})

    def shot(self, id, pos, yaw, pitch):
        """A camera spot only a beat moves to (never a stand button in the hunt)."""
        self.data.setdefault("shots", []).append({"id": id, "label": id, "pos": list(pos), "yaw": yaw, "pitch": pitch})

    def beat(self, id, show=(), hide=(), stand=None, sfx=None, voice=None):
        """What the scene does at a moment of a game: show and hide objects, move the
        camera, play a sound. Objects a beat shows should start in "hidden"."""
        b = {}
        if show:
            b["show"] = list(show)
        if hide:
            b["hide"] = list(hide)
        if stand:
            b["stand"] = stand
        if sfx:
            b["sfx"] = sfx
        if voice:
            b["voice"] = voice
        self.data.setdefault("beats", {})[id] = b

    def hidden(self, *ids):
        self.data.setdefault("hidden", []).extend(ids)

    def pictures(self, *names):
        """Art the 2D screens draw (portraits, photo cards), handed to ForgeWorld."""
        self.data.setdefault("pictures", []).extend(names)

    def spot(self, id, props, stand, close=None, lift=None):
        """close: close-up distance (m); lift: extra camera height for things on the floor."""
        s = {"id": id, "props": props, "stand": stand}
        if close is not None:
            s["close"] = close
        if lift is not None:
            s["lift"] = lift
        self.data["spots"].append(s)

    def guardrail(self, group, a, b, *, mid=True, toe=True, posts_every=2.4):
        """A run of guardrail along the edge from a to b (x, z on the deck).

        Top rail at 42 in (1926.502(b)(1): 42 in plus or minus 3), midrail halfway
        (1926.502(b)(2)(i)), toe board 3.5 in tall (1926.502(j)(3)). California asks
        42 to 45 in (8 CCR 1620), so 42 in passes both. mid=False or toe=False builds
        the run without that piece: that's how the hunt's defects are made.
        """
        ax, az = a
        bx, bz = b
        length = ((bx - ax) ** 2 + (bz - az) ** 2) ** 0.5
        n = max(1, round(length / posts_every))
        top, middle = 42 * IN, 21 * IN
        for i in range(n + 1):
            t = i / n
            x, z = ax + (bx - ax) * t, az + (bz - az) * t
            self.pipe((x, 0, z), (x, top + 0.02, z), r=0.024, color=SAFETY_YELLOW, group=group)
        self.pipe((ax, top, az), (bx, top, bz), r=0.021, color=STEEL, group=group)
        if mid:
            self.pipe((ax, middle, az), (bx, middle, bz), r=0.021, color=STEEL, group=group)
        if toe:
            # A plywood board standing on edge along the run, on the inside of the posts.
            cx, cz = (ax + bx) / 2, (az + bz) / 2
            along_x = abs(bx - ax) >= abs(bz - az)
            size = [length, 3.5 * IN, 0.019] if along_x else [0.019, 3.5 * IN, length]
            self.box(f"{group}-toe", (cx, 0, cz), size, surface="plywood", group=group, tile=1.2)

    def write(self, name: str):
        OUT.mkdir(parents=True, exist_ok=True)
        path = OUT / f"{name}.layout.json"
        path.write_text(json.dumps(self.data, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {path.relative_to(HERE.parent.parent)}: "
              f"{len(self.data['props'])} props, {len(self.data['boxes'])} boxes, "
              f"{len(self.data['pipes'])} tubes, {len(self.data['spots'])} spots")


# ----------------------------------------------------------------------------- Edge Work


def edge_work() -> Layout:
    """Level six of the Level Six build: a 16 x 12 m concrete deck, 5 floors up.

    The deck walk (hazard hunt) has 7 things wrong and 4 that are fine. Spot ids match
    backend/data/library/construction/focus_four/games/deckwalk.game.json.
      wrong: open-edge (critical), rail-east, hole-loose (critical), tools-edge,
             ladder, harness, conduit-anchor (critical)
      fine:  rail-north, hole-good, anchor-good, extinguisher
    """
    L = Layout(
        "EdgeWork",
        "Edge Work (Site Walk, working at heights): level six deck of a concrete frame "
        "building. Generated by Tools~/construction3d/make_layouts.py: edit that, not this file.",
    )
    W, D = 16.0, 12.0
    hole_loose = (2.5, 0.5, 1.2, 1.2)
    hole_good = (-3.0, 1.5, 1.0, 1.0)
    hole_ladder = (-5.5, 4.0, 0.9, 1.4)
    L.data["room"] = {
        "open": True,
        "size": [W, 3.6, D],
        "floor": "brushed_concrete",
        "floorTile": 2.5,
        "slab": 0.25,
        "holes": [list(hole_loose), list(hole_good), list(hole_ladder)],
        "levelsBelow": 5,
        "storey": 3.6,
        "structure": "rough_concrete",
        "columns": [[x, z] for x in (-6.0, 0.0, 6.0) for z in (-4.0, 4.0)],
        "ground": "dry_ground_01",
        # Big enough that its edge sits below the horizon from six storeys up.
        "groundSize": 1500.0,
        "groundTile": 4.0,
        "hdri": "qwantani_noon_puresky",
        "skyExposure": 1.0,
        "ambient": 1.0,
        "reflections": 0.9,
        "sun": {"euler": [55, 150], "intensity": 1.6, "color": [1.0, 0.96, 0.88]},
        "far": 400,
    }
    half_w, half_d = W / 2, D / 2

    # --- edges -------------------------------------------------------------------
    # North, west half: a full guardrail (fine). North, east half: nothing at all.
    L.guardrail("rail-north", (-half_w, half_d - 0.1), (0.0, half_d - 0.1))
    # The open edge needs something the learner can tap: the bare slab edge itself,
    # a thin strip of the same concrete along the drop.
    L.box("edge-open", (4.0, 0, half_d - 0.12), [7.6, 0.01, 0.24], color=[0.4, 0.39, 0.37])
    # East: posts and a top rail only. Midrail and toe board missing.
    L.guardrail("rail-east", (half_w - 0.1, -half_d + 0.6), (half_w - 0.1, half_d - 0.1), mid=False, toe=False)
    # West: top rail and midrail, but the toe board is missing on the north stretch,
    # right where someone has left a toolbox, a sledgehammer and a bag of grout.
    L.guardrail("rail-west-south", (-half_w + 0.1, -half_d + 0.6), (-half_w + 0.1, 0.0))
    L.guardrail("rail-west-north", (-half_w + 0.1, 0.0), (-half_w + 0.1, half_d - 0.1), toe=False)
    L.prop("toolbox-edge", "metal_toolbox", (-half_w + 0.35, 0, 2.4), rotY=80)
    L.prop("sledge-edge", "sledgehammer_01", (-half_w + 0.3, 0, 3.1), rotY=10, tilt=90)
    L.prop("bag-edge", "cement_bag", (-half_w + 0.45, 0, 3.9), rotY=95)

    # South: the stair and elevator core, a concrete wall with the site banner.
    L.box("core-wall", (0, 0, -half_d + 0.2), [W, 3.4, 0.4], surface="concrete_wall_004", tile=2.5)
    L.decal("banner", "banner-trainovations", (-3.5, 2.5, -half_d + 0.41), [2.1, 0.56], rotY=0)
    L.decal("site-board", "sign-level-six", (2.5, 2.2, -half_d + 0.41), [1.8, 1.2], rotY=0)
    L.decal("floor-number", "sign-l6", (6.5, 2.4, -half_d + 0.41), [0.6, 0.6], rotY=0)

    # Columns for level seven, formed up to full height on the south row.
    for x in (-6.0, 0.0, 6.0):
        L.box(f"column-{int(x)}", (x, 0, -4.0), [0.6, 3.4, 0.6], surface="rough_concrete", tile=1.5)

    # --- holes -------------------------------------------------------------------
    # The loose cover: plywood shoved off-square, not cleated down, no marking. A
    # 0.3 m strip of the opening shows on one side. 1926.502(i)(3) secured, (i)(4) marked.
    hx, hz, hw, hd = hole_loose
    L.box("cover-loose", (hx + 0.32, 0, hz - 0.08), [hw + 0.05, 0.019, hd + 0.05], surface="plywood", rotY=11, tile=1.2)
    # The good cover: bigger than the hole, cleated so it can't slide, "HOLE" stencilled.
    gx, gz, gw, gd = hole_good
    L.box("cover-good", (gx, 0, gz), [gw + 0.3, 0.019, gd + 0.3], surface="plywood", tile=1.2)
    for i, (dx, dz) in enumerate(((0.62, 0), (-0.62, 0), (0, 0.62), (0, -0.62))):
        size = [0.04, 0.04, 1.2] if dx else [1.2, 0.04, 0.04]
        L.box(f"cover-good-cleat-{i}", (gx + dx, 0.019, gz + dz), size, surface="plywood", group="cover-good-cleats")
    L.decal("cover-good-stencil", "stencil-hole", (gx, 0.021, gz), [0.9, 0.45], rotY=0, floor=True, cutout=True)

    # The ladder opening: guarded on three sides, open on the south for the ladder.
    lx, lz, lw, ld = hole_ladder
    x0, x1, z0, z1 = lx - lw / 2 - 0.1, lx + lw / 2 + 0.1, lz - ld / 2, lz + ld / 2 + 0.1
    L.guardrail("rail-ladder-w", (x0, z0), (x0, z1), posts_every=1.6)
    L.guardrail("rail-ladder-e", (x1, z0), (x1, z1), posts_every=1.6)
    L.guardrail("rail-ladder-n", (x0, z1), (x1, z1), posts_every=1.2)
    # A 3.7 m extension ladder from level five, leaning north 15 degrees, so its top
    # lands flush with the deck: nothing to hold when you step off. 1926.1053(b)(1)
    # wants the rails 3 ft (0.9 m) above the landing.
    L.prop("ladder", "ladder_sectioned_01", (lx, -3.6, lz - 0.45), rotY=0, scale=1.75, tilt=15)
    # Self-closing swing gate across the open south side, so nobody walks straight
    # into the hole while the ladder isn't in use [1926.502(b)(13)]. The review caught
    # the opening with no gate; the only thing wrong up here now is the flush ladder top.
    L.pipe((x0, 1.07, z0), (x1, 1.07, z0), r=0.019, color=SAFETY_YELLOW, group="ladder")
    L.pipe((x0, 0.53, z0), (x1, 0.53, z0), r=0.019, color=SAFETY_YELLOW, group="ladder")
    L.pipe((x1, 0.0, z0), (x1, 1.07, z0), r=0.022, color=SAFETY_YELLOW, group="ladder")

    # --- gear and anchors --------------------------------------------------------
    # The gang box with a harness dropped on the deck beside it. The cut-out photo shows
    # cut webbing on a shoulder strap: you only see it close up, which is the point
    # (inspect before use).
    L.prop("gang-box", "metal_tool_chest", (-1.5, 0, -3.3), rotY=0)
    # Life size: a harness laid flat is about 0.45 m across and 0.5 m long.
    # It lies on the deck beside the box (the chest's lid is open, so nothing sits on it).
    L.decal("harness-cut", "harness-cut", (-0.75, 0.004, -3.0), [0.42, 0.47], rotY=20, floor=True, cutout=True)
    # Conduit rises up the middle column and runs across its face at shoulder height,
    # with a lanyard choked round the horizontal run. The cut-out photo was shot that
    # way (conduit across the top, lanyard hanging), so the 3D pipe sits where the
    # photo's pipe is: 0.035 m below the decal's top edge, at life size (3/4 in EMT).
    L.pipe((-0.45, 0.25, -3.68), (-0.45, 1.72, -3.68), r=0.012, color=CONDUIT, id="conduit")
    L.pipe((-0.45, 1.72, -3.68), (0.85, 1.72, -3.68), r=0.012, color=CONDUIT, id="conduit-run")
    L.decal("lanyard-conduit", "lanyard-conduit", (0.15, 1.605, -3.665), [0.167, 0.3], rotY=0, cutout=True)
    # A rated anchor post bolted to the slab with its yellow tag (fine).
    L.box("anchor-base", (4.5, 0, 2.0), [0.26, 0.02, 0.26], color=SAFETY_YELLOW, group="anchor-good", smooth=0.5)
    L.pipe((4.5, 0.02, 2.0), (4.5, 0.48, 2.0), r=0.035, color=SAFETY_YELLOW, group="anchor-good")
    # Four bolt heads on the plate corners. Without them the review read the post as
    # sitting loose on the slab, which is the opposite of what this "fine" spot teaches.
    for bx in (-0.09, 0.09):
        for bz in (-0.09, 0.09):
            L.box(f"anchor-bolt-{bx}-{bz}", (4.5 + bx, 0.02, 2.0 + bz), [0.04, 0.025, 0.04], color=[0.32, 0.33, 0.35], group="anchor-good", smooth=0.3)
    L.pipe((4.42, 0.5, 2.0), (4.58, 0.5, 2.0), r=0.012, color=STEEL, group="anchor-good")
    L.decal("anchor-tag", "tag-anchor", (4.5, 0.3, 1.96), [0.1, 0.16], rotY=180)

    # --- the rest of a working deck (scenery, not spots) -------------------------
    L.prop("extinguisher", "korean_fire_extinguisher_01", (5.2, 0, -5.55), rotY=0)
    L.prop("generator", "portable_generator", (-6.6, 0, -4.9), rotY=20)
    L.prop("flood-lights", "flood_lights", (6.8, 0, -1.0), rotY=-90, scale=0.7)
    L.prop("bags-stack", "cement_bag", (-2.6, 0, -4.9), rotY=0)
    L.prop("bags-stack-2", "cement_bag", (-2.6, 0.18, -4.9), rotY=8)
    L.prop("toolbox-2", "metal_toolbox", (1.6, 0, -4.9), rotY=-20)

    # --- where the learner stands ------------------------------------------------
    eye = 1.65
    # --- street level ---------------------------------------------------------------
    # Things of known size on the ground 18 m down, so looking over the open edge reads
    # as a drop and not as more floor. From the open-edge close-up (1.2 m back, eye
    # 1.75 m up) the deck hides everything nearer than about 13 m out and the frame
    # reaches about 40 m, so the street, containers and trailer sit in that band.
    # Plain boxes: they are far away and seen from above.
    gy = -5 * 3.6
    L.box("street", (0, gy, 30), [600, 0.05, 10], color=[0.16, 0.16, 0.17], smooth=0.15)
    L.box("street-line", (0, gy + 0.05, 30), [600, 0.01, 0.15], color=[0.85, 0.72, 0.2])
    L.box("curb", (0, gy, 24.9), [600, 0.15, 0.3], color=[0.62, 0.61, 0.58])
    L.box("container-1", (2.0, gy, 19.0), [6.06, 2.59, 2.44], color=[0.55, 0.2, 0.12], rotY=8)
    L.box("container-2", (8.5, gy, 20.0), [6.06, 2.59, 2.44], color=[0.15, 0.3, 0.5], rotY=-4)
    L.box("trailer", (-7.0, gy, 19.5), [10.0, 3.0, 3.0], color=[0.86, 0.86, 0.83])
    L.box("pickup-1", (-2.0, gy, 27.5), [5.5, 1.9, 2.0], color=[0.72, 0.72, 0.74])
    L.box("pickup-2", (14.0, gy, 32.0), [5.5, 1.9, 2.0], color=[0.12, 0.12, 0.13])
    L.box("rebar-stack", (5.0, gy, 15.5), [6.0, 0.5, 1.2], color=[0.35, 0.2, 0.12])
    # No skyline yet: plain boxes for distant buildings looked worse than open desert.
    # A painted Las Vegas backdrop (a panorama on a far cylinder) is the planned fix.

    L.stand("stairs", "Stairs", (-4.0, eye, -4.6), yaw=25, pitch=10)
    L.stand("middle", "Middle", (0.8, eye, -1.6), yaw=15, pitch=14)
    L.stand("east", "East side", (5.2, eye, -2.6), yaw=30, pitch=14)
    L.stand("ladder", "Ladder", (-4.2, eye, 1.4), yaw=-40, pitch=16)

    # --- spots (ids match the game file) -----------------------------------------
    # Close in and high, so the close-up looks over the edge at the street 18 m down.
    L.spot("open-edge", ["edge-open"], "east", close=1.2, lift=1.6)
    L.spot("rail-east", ["rail-east"], "east", close=3.2, lift=0.6)
    L.spot("hole-loose", ["cover-loose"], "middle", close=1.2, lift=1.2)
    L.spot("tools-edge", ["toolbox-edge", "sledge-edge", "bag-edge"], "ladder", close=1.6, lift=1.0)
    L.spot("ladder", ["ladder"], "ladder", close=1.6, lift=3.0)
    L.spot("harness", ["harness-cut"], "stairs", close=0.75, lift=0.95)
    L.spot("conduit-anchor", ["lanyard-conduit"], "middle", close=0.7)
    L.spot("rail-north", ["rail-north"], "middle", close=3.4, lift=0.6)
    L.spot("hole-good", ["cover-good"], "stairs", close=1.1, lift=1.2)
    L.spot("anchor-good", ["anchor-good"], "east", close=0.7, lift=0.5)
    L.spot("extinguisher", ["extinguisher"], "east", close=0.7, lift=0.2)

    your_call_first_week(L, eye)
    return L


# ----------------------------------------------------------------------------- Scaffold Inspection

SCAFFOLD_BLUE = [0.16, 0.33, 0.56]  # painted frames: most rental frames are blue, red or yellow
GALV = [0.66, 0.68, 0.70]  # galvanized braces and rails
PLANK = [1.0, 0.95, 0.86]  # tint over the plywood scan: clean scaffold-grade lumber
PLANK_OLD = [0.74, 0.72, 0.68]  # grey, weathered, mortar-stained: ugly, and still fine
BLOCK = [0.63, 0.63, 0.61]  # concrete masonry block


def scaffold() -> Layout:
    """A 3-bay, 2-lift frame scaffold on the north wall of the Level Six build.

    The learner walks it the way the competent person does before the shift
    (1926.451(f)(3)): feet first, then frames and braces, then up top for planks, rails
    and access. Spot ids match
    backend/data/library/construction/focus_four/games/scaffold.game.json.
      wrong: block-leg (critical), end-rail (critical), plank-tip (critical),
             plank-gap, brace-loose, bent-leg, edge-material
      fine:  sill-good, planks-lap, wall-side, ladder

    Real sizes, because the rules are sizes: 5 ft wide x 6 ft 4 in frames, 7 ft bays,
    8 ft planks (and one 10 ft plank that shouldn't be there). An 8 ft plank on a 7 ft bay sits 6 in past each support, and the
    planks of the next bay lap it by 12 in right over the frame: exactly the minimums in
    1926.451(b)(4) and (b)(7), so the "fine" laps really are fine. Top deck about 13.5 ft
    up (guardrails needed: over 10 ft federal, 7.5 ft California). Height 13.5 ft over a
    5 ft base is 2.7 to 1, under the 4 to 1 where ties to the wall start
    (1926.451(c)(1)), so there are none and that is correct.

    Layout: the wall faces north along z = 0. The scaffold stands on dirt north of it
    and the learner looks south at it with the sun behind them, so nothing they have to
    judge is in shadow.
    """
    L = Layout(
        "ScaffoldInspection",
        "Scaffold Inspection (Site Walk): a frame scaffold on the north wall of the Level "
        "Six build, checked before the shift. Generated by Tools~/construction3d/make_layouts.py: "
        "edit that, not this file.",
    )
    L.data["room"] = {
        "open": True,
        # The "deck" here is the compacted pad the scaffold stands on, at grade. y is 6 m
        # so the light probes reach the top deck where the learner also stands.
        "size": [22.0, 6.0, 13.0],
        "floor": "dry_ground_01",
        "floorTile": 4.0,
        "slab": 0.25,
        "holes": [],
        "levelsBelow": 0,
        # The open desert starts 2 cm under the pad so the two never fight for the same pixel.
        "groundY": -0.02,
        "ground": "dry_ground_01",
        "groundSize": 1500.0,
        "groundTile": 4.0,
        "hdri": "qwantani_noon_puresky",
        "skyExposure": 1.0,
        "ambient": 1.0,
        "reflections": 0.9,
        "sun": {"euler": [55, 160], "intensity": 1.6, "color": [1.0, 0.96, 0.88]},
        "far": 400,
    }

    FW = 60 * IN  # frame width, wall side to outside
    FH = 76 * IN  # frame height: 6 ft 4 in
    BAY = 84 * IN  # 7 ft bays
    PLANK_LEN = 96 * IN  # 8 ft planks
    PW, PT = 9.25 * IN, 1.5 * IN  # a 2x10 really measures 1.5 x 9.25 in
    ZI = 0.21  # wall-side legs: puts the deck edge about 10 in off the wall (14 in is the limit)
    ZO = ZI + FW
    XS = [-1.5 * BAY, -0.5 * BAY, 0.5 * BAY, 1.5 * BAY]  # the four frame lines, west to east
    LEG_R = 0.024
    FOOT = 0.20  # ground to the bottom of the first frame: mudsill, base plate, screw jack
    Y1, Y2 = FOOT + FH, FOOT + 2 * FH  # top of lift one, top of lift two
    LOW = Y2 + LEG_R  # underside of the planks that sit on the frames
    DECK = LOW + PT  # top of the lower planks: what "platform height" means below
    TOP, MID = DECK + 42 * IN, DECK + 21 * IN  # 42 in top rail passes federal (38-45) and California (42-45)

    # --- the building --------------------------------------------------------------
    L.box("wall", (0, 0, -0.2), [22.0, 21.6, 0.4], surface="concrete_wall_004", tile=2.5)
    for k in range(1, 6):  # slab edges showing as bands, one a storey
        L.box(f"band-{k}", (0, k * 3.6 - 0.25, -0.1), [22.0, 0.25, 0.23], surface="rough_concrete", tile=2.0, group="bands")
    L.decal("banner", "banner-trainovations", (-7.2, 2.6, 0.012), [2.1, 0.56], rotY=0)
    L.decal("site-board", "sign-level-six", (7.6, 1.9, 0.012), [1.8, 1.2], rotY=0)

    # --- feet ------------------------------------------------------------------------
    def foot(x, z, *, sill="sills", worn=False, rot=0):
        """Mudsill (a 2x10 about 18 in long), steel base plate, screw jack: 1926.451(c)(2)."""
        L.box(f"sill-{x:.1f}-{z:.1f}", (x, 0, z), [0.46, PT, PW], surface="plywood", tile=1.2,
              color=PLANK_OLD if worn else PLANK, group=sill, rotY=rot)
        L.box(f"plate-{x:.1f}-{z:.1f}", (x, PT, z), [0.15, 0.006, 0.15], color=[0.3, 0.31, 0.33], smooth=0.4, group=sill)
        L.pipe((x, PT, z), (x, FOOT + 0.02, z), r=0.017, color=GALV, group=sill)
        L.pipe((x, FOOT - 0.045, z), (x, FOOT - 0.02, z), r=0.04, color=GALV, group=sill)  # the jack's adjusting nut

    BLOCK_LEG = (XS[2], ZO)
    GOOD_SILL = (XS[0], ZO)
    for x in XS:
        for z in (ZI, ZO):
            if (x, z) == BLOCK_LEG:
                continue
            if (x, z) == GOOD_SILL:
                # Fine, on purpose the scruffiest foot on the job: grey split lumber, set
                # a little off square. Ugly, and exactly what the rule asks for.
                foot(x, z, sill="sill-good", worn=True, rot=12)
            else:
                foot(x, z)
    # The bad foot (critical): no mudsill and no base plate. The jack stem sits on two
    # loose concrete blocks, the top one turned and hanging over. Blocks crack and roll.
    bx, bz = BLOCK_LEG
    L.box("block-low", (bx + 0.02, 0, bz + 0.01), [0.39, 0.092, 0.19], surface="rough_concrete", tile=0.8, color=BLOCK, group="block-leg", rotY=4)
    L.box("block-high", (bx - 0.03, 0.092, bz + 0.03), [0.39, 0.092, 0.19], surface="rough_concrete", tile=0.8, color=BLOCK, group="block-leg", rotY=-24)
    L.pipe((bx, 0.184, bz), (bx, FOOT + 0.02, bz), r=0.017, color=GALV, group="block-leg")

    # --- frames, braces --------------------------------------------------------------
    BENT = (XS[1], ZO, 0)  # (frame line, leg, lift) of the bent leg
    for lift, y0 in enumerate((FOOT, Y1)):
        for x in XS:
            for z in (ZI, ZO):
                if (x, z, lift) == BENT:
                    # Backed into by a truck: the leg is kinked sideways a hand's width, a
                    # third of the way up (sideways so it shows from the front stand).
                    # Three straight pieces read as a kink.
                    k = y0 + 0.62
                    L.pipe((x, y0, z), (x, k - 0.16, z), r=LEG_R, color=SCAFFOLD_BLUE, group="bent-leg")
                    L.pipe((x, k - 0.16, z), (x + 0.15, k, z + 0.04), r=LEG_R, color=SCAFFOLD_BLUE, group="bent-leg")
                    L.pipe((x + 0.15, k, z + 0.04), (x, k + 0.2, z), r=LEG_R, color=SCAFFOLD_BLUE, group="bent-leg")
                    L.pipe((x, k + 0.2, z), (x, y0 + FH, z), r=LEG_R, color=SCAFFOLD_BLUE, group="frames")
                else:
                    L.pipe((x, y0, z), (x, y0 + FH, z), r=LEG_R, color=SCAFFOLD_BLUE, group="frames")
            # The bearer the planks sit on, a ledger lower down, and two short stiffeners.
            L.pipe((x, y0 + FH, ZI), (x, y0 + FH, ZO), r=LEG_R, color=SCAFFOLD_BLUE, group="frames")
            L.pipe((x, y0 + FH - 0.46, ZI), (x, y0 + FH - 0.46, ZO), r=0.017, color=SCAFFOLD_BLUE, group="frames")
            for z, s in ((ZI, 1), (ZO, -1)):
                L.pipe((x, y0 + FH - 0.92, z), (x, y0 + FH - 0.46, z + s * 0.4), r=0.013, color=SCAFFOLD_BLUE, group="frames")

    LOOSE = (1, ZO, 1)  # (bay, face, lift) where a brace has come off its pin
    for lift, y0 in enumerate((FOOT, Y1)):
        lo, hi = y0 + 0.36, y0 + 1.58  # brace studs sit 4 ft apart up the leg
        for bay in range(3):
            xa, xb = XS[bay], XS[bay + 1]
            for z, out in ((ZI, -0.035), (ZO, 0.035)):
                zz = z + out  # braces pin to the outside of the legs
                if (bay, z, lift) == LOOSE:
                    # One brace is still pinned at both ends. The other has slipped its
                    # lower pin and hangs straight down from the upper one, so this bay
                    # is only half braced (1926.452(c)(2): connections secured).
                    L.pipe((xa, lo, zz), (xb, hi, zz), r=0.013, color=GALV, group="brace-loose")
                    L.pipe((xa + 0.02, hi, zz + 0.022), (xa + 0.3, hi - 2.42, zz + 0.022), r=0.013, color=GALV, group="brace-loose")
                    continue
                L.pipe((xa, lo, zz), (xb, hi, zz), r=0.013, color=GALV, group="braces")
                L.pipe((xa, hi, zz + out * 0.6), (xb, lo, zz + out * 0.6), r=0.013, color=GALV, group="braces")

    # --- top deck: planks ------------------------------------------------------------
    # Everything wrong up top is in the east bay, where the masons were working when
    # they knocked off: the west and middle bays are clean. That is deliberate. The
    # close-up of a "fine" spot must never have a hazard in the back of the picture,
    # and on a 21 ft scaffold the only way to be sure is to keep them a bay apart.
    rows = [ZI + 0.057 + PW / 2 + i * (PW + 0.006) for i in range(6)]  # six 2x10s fill a 5 ft frame
    def plank(id, bay, row, y, *, slide=0.0, old=False, group="planks"):
        cx = (XS[bay] + XS[bay + 1]) / 2 + slide
        L.box(id, (cx, y, rows[row]), [PLANK_LEN, PT, PW], surface="plywood", tile=1.6,
              color=PLANK_OLD if old else PLANK, group=group)

    GAP_ROW, LONG_ROW = 1, 3
    for row in range(6):
        # West and east bays sit on the frames; the middle bay's planks lap on top of them.
        plank(f"plank-w{row}", 0, row, LOW, old=row in (1, 2, 4))
        plank(f"plank-m{row}", 1, row, DECK, old=row in (0, 3, 5))
        if row == GAP_ROW:
            # One plank was never put back. A 9 in slot, 13 ft up (1926.451(b)(1)).
            continue
        if row == LONG_ROW:
            # Critical: someone filled this row with a 10 ft plank. Its west end is where
            # it belongs, so the extra 2 ft all hangs off the east end: 30 in past the end
            # frame, where 12 in is the limit for a plank this size (1926.451(b)(5)).
            # Step out on it and it tips like a seesaw, at the end that also has no rail.
            long = 120 * IN
            L.box("plank-tip", (XS[2] - 6 * IN + long / 2, LOW, rows[row]), [long, PT, PW], surface="plywood", tile=1.6, color=PLANK_OLD)
        else:
            plank(f"plank-e{row}", 2, row, LOW)
    # Tap targets for edges where the question is what is NOT there (same trick as Edge
    # Work's open edge): a thin strip along the edge. The plank gap needs none: its spot
    # names the planks either side, and the lap's spot names its mortar stains.
    L.box("edge-east", (XS[3] + 6 * IN - 0.012, DECK, (ZI + ZO) / 2), [0.024, 0.004, FW - 0.1], color=[0.2, 0.16, 0.12])
    L.box("edge-wall", ((XS[0] + XS[1]) / 2, DECK, rows[0] - PW / 2 + 0.02), [BAY - 0.4, 0.004, 0.024], color=[0.2, 0.16, 0.12])
    # The lap the learner is asked about (fine): middle planks over west planks at the
    # second frame, 12 in of overlap, with a season of mortar on them.
    L.decal("mortar-1", "mortar-splat", (XS[1] - 0.68, DECK + 0.003, 1.15), [0.9, 0.7], rotY=20, floor=True, cutout=True)
    L.decal("mortar-2", "mortar-splat", (XS[1] + 0.02, DECK + PT + 0.003, 0.8), [0.8, 0.62], rotY=200, floor=True, cutout=True)

    # --- top deck: rails -------------------------------------------------------------
    for x in XS:  # the outside posts carry the rails; wall-side legs stop at the deck
        L.pipe((x, Y2, ZO), (x, TOP + 0.03, ZO), r=LEG_R, color=SCAFFOLD_BLUE, group="rail-posts")
    for bay in range(3):
        xa, xb = XS[bay], XS[bay + 1]
        L.pipe((xa, TOP, ZO), (xb, TOP, ZO), r=0.019, color=GALV, group="rail-front")
        L.pipe((xa, MID, ZO), (xb, MID, ZO), r=0.019, color=GALV, group="rail-front")
        if bay != 2:
            # Toe boards on the west and middle bays. The east bay's is missing, and
            # that is where the block got stacked.
            L.box(f"toe-{bay}", ((xa + xb) / 2, DECK, ZO - 0.04), [BAY, 3.5 * IN, 0.019], surface="plywood", tile=1.2, group="toe-boards")
    # West end: a full end rail that swings as the gate at the top of the ladder
    # (painted yellow so people find it). East end: nothing at all. That's the defect.
    L.pipe((XS[0], Y2, ZI), (XS[0], TOP + 0.03, ZI), r=LEG_R, color=SCAFFOLD_BLUE, group="rail-posts")
    L.pipe((XS[0], TOP, ZI), (XS[0], TOP, ZO), r=0.019, color=SAFETY_YELLOW, group="ladder")
    L.pipe((XS[0], MID, ZI), (XS[0], MID, ZO), r=0.019, color=SAFETY_YELLOW, group="ladder")

    # --- access: hook-on ladder at the west end (fine) -------------------------------
    # Bottom rung 18 in off the ground (24 in is the limit), rungs a foot apart, rails
    # carried past the deck to the top rail so there is something to hold stepping off
    # (1926.451(e)(2)).
    lx, lz = XS[0] - 0.19, (ZI + ZO) / 2 + 0.25
    for dz in (-0.21, 0.21):
        L.pipe((lx, 0.3, lz + dz), (lx, TOP, lz + dz), r=0.017, color=SAFETY_YELLOW, group="ladder")
    y = 18 * IN
    while y < DECK + 0.05:
        L.pipe((lx, y, lz - 0.21), (lx, y, lz + 0.21), r=0.013, color=SAFETY_YELLOW, group="ladder")
        y += 12 * IN
    for hy in (Y1 - 0.46, Y1, Y2 - 0.46, Y2):  # hooks onto the frame's horizontals
        for dz in (-0.21, 0.21):
            L.pipe((lx, hy + 0.03, lz + dz), (XS[0], hy + 0.03, lz + dz), r=0.012, color=SAFETY_YELLOW, group="ladder")
    L.decal("scaffold-tag", "tag-scaffold", (XS[0] - 0.03, 1.5, ZO - 0.42), [0.16, 0.26], rotY=-90)

    # --- material at the edge (defect) -----------------------------------------------
    # Block stacked two high against the outside rail of the east bay, where there is
    # no toe board, with a bag of mortar: one nudge and it lands on whoever is below.
    n = 0
    for i, x in enumerate((1.36, 1.78, 2.2)):
        for layer in range(2 if i < 2 else 1):
            L.box(f"edge-block-{n}", (x, DECK + layer * 0.19, ZO - 0.115 + (0.05 if layer else 0)), [0.39, 0.19, 0.19],
                  surface="rough_concrete", tile=0.8, color=BLOCK, group="edge-material", rotY=(-3, 5, 2)[i] + layer * 4)
            n += 1
    L.prop("edge-bag", "cement_bag", (2.72, DECK, ZO - 0.27), rotY=4)

    # --- the rest of the yard (scenery, not spots) -----------------------------------
    L.prop("generator", "portable_generator", (7.2, 0, 2.6), rotY=200)
    L.prop("gang-box", "metal_tool_chest", (-7.4, 0, 1.2), rotY=0)
    L.prop("bags-1", "cement_bag", (5.4, 0, 0.9), rotY=0)
    L.prop("bags-2", "cement_bag", (5.4, 0.18, 0.9), rotY=7)
    L.prop("bags-3", "cement_bag", (6.1, 0, 0.95), rotY=-5)
    # A cube of block on a pallet waiting to go up: plain boxes, it is only set dressing.
    L.box("pallet", (-6.0, 0, 3.4), [1.2, 0.14, 1.0], surface="plywood", tile=1.2, color=PLANK_OLD)
    for layer in range(3):
        L.box(f"cube-{layer}", (-6.0, 0.14 + layer * 0.2, 3.4), [1.17, 0.195, 0.97], surface="rough_concrete", tile=0.4, color=BLOCK, group="cube", rotY=layer % 2)
    # Spare planks leaning nowhere: stacked flat on dunnage, the right way to keep them.
    for i in range(4):
        L.box(f"spare-{i}", (3.6 + (i % 2) * 0.03, 0.09 + i * PT, 4.6), [PLANK_LEN, PT, PW], surface="plywood", tile=1.6, color=PLANK, rotY=78, group="spares")
    for dz in (-0.9, 0.9):
        L.box(f"dunnage-{dz}", (3.6 + dz * 0.2, 0, 4.6 + dz), [0.5, 0.09, 0.09], surface="plywood", tile=1.2, color=PLANK_OLD, rotY=78, group="spares")

    # --- where the learner stands ----------------------------------------------------
    eye = 1.65
    up = DECK + eye
    # West is due west of the ladder, looking along the wall: from there the deck
    # itself hides what is stacked on the far bay, so the ladder and the good mudsill
    # can be judged with nothing else in the picture.
    L.stand("west", "West end", (-7.2, eye, 1.25), yaw=88, pitch=-12)
    L.stand("front", "Front", (0.0, eye, 7.8), yaw=180, pitch=-8)
    L.stand("east", "East end", (6.2, eye, 5.0), yaw=-125, pitch=-7)
    L.stand("top-west", "Top, west", (-2.6, up, 0.95), yaw=90, pitch=22)
    L.stand("top-mid", "Top, middle", (0.3, up, 0.95), yaw=90, pitch=26)

    # --- spots (ids match the game file) ---------------------------------------------
    L.spot("block-leg", ["block-leg"], "east", close=1.1, lift=0.5)
    L.spot("end-rail", ["edge-east"], "top-mid", close=2.4, lift=1.5)
    L.spot("plank-tip", ["plank-tip"], "top-mid", close=1.9, lift=1.6)
    L.spot("plank-gap", [f"plank-e{GAP_ROW - 1}", f"plank-e{GAP_ROW + 1}"], "top-mid", close=1.6, lift=1.6)
    L.spot("brace-loose", ["brace-loose"], "front", close=3.4, lift=0.0)
    L.spot("bent-leg", ["bent-leg"], "front", close=1.3, lift=0.25)
    L.spot("edge-material", ["edge-material", "edge-bag"], "top-mid", close=1.7, lift=1.2)
    # The four fine ones are framed tight and steep so only the thing itself is in shot.
    L.spot("sill-good", ["sill-good"], "west", close=0.8, lift=0.9)
    L.spot("planks-lap", ["mortar-1", "mortar-2"], "top-west", close=0.6, lift=1.9)
    # From the middle stand, looking back west along the wall, so the gap shows as a
    # slot between deck and wall (and the east bay is behind the camera).
    L.spot("wall-side", ["edge-wall"], "top-mid", close=1.4, lift=1.0)
    L.spot("ladder", ["ladder"], "west", close=2.2, lift=-1.6)
    return L


# Cut-out heights and aspect ratios (width / height) of the role-play cast, from
# Tools~/construction3d/cut_roleplay.py. A person is drawn 1.75 m tall.
CAST = {"foreman": 0.586, "marco": 0.347}
PERSON = 1.75


def facing(pos, at):
    """rotY that turns a cut-out at pos to face a camera at `at` (x, z)."""
    import math

    return round(math.degrees(math.atan2(at[0] - pos[0], at[1] - pos[1])), 1)


def your_call_first_week(L: Layout, eye: float) -> None:
    """"Your Call: First Week" (role-play, focus_four.firstweek) on this same deck.

    The learner is Dani, so she is never in the scene: the camera is her eyes. Hector
    (foreman) and Marco (ironworker) are photo cut-outs that a beat shows where the talk
    happens. Each game beat id <b> has a layout beat fw-<b> (the view config's "set"),
    and "fw-reset" hides everyone first. The camera spots are "shots", so the deck
    walk's stand buttons don't change.
    """
    shots = {
        "fw-gang": ((-3.6, eye, -1.2), 150, 8),  # by the gang box, looking back at it
        "fw-edge": ((1.2, eye, 0.6), 20, 10),  # toward the open north edge
        "fw-ladder": ((-3.4, eye, 0.6), -35, 12),  # the ladder opening and west rail
        "fw-conduit": ((0.6, eye, -1.2), 180, 6),  # turned round to the conduit column
    }
    for id, (pos, yaw, pitch) in shots.items():
        L.shot(id, pos, yaw, pitch)

    def person(id, who, x, z, shot):
        aspect = CAST[who]
        at = shots[shot][0]
        L.decal(id, f"roleplay/{who}", (x, PERSON / 2, z), [round(PERSON * aspect, 3), PERSON],
                rotY=facing((x, z), (at[0], at[2])), cutout=True)

    person("fw-hector-gang", "foreman", -2.3, -3.1, "fw-gang")
    person("fw-hector-edge", "foreman", 2.4, 3.4, "fw-edge")
    person("fw-hector-ladder", "foreman", -4.3, 2.9, "fw-ladder")
    person("fw-hector-mid", "foreman", 1.6, -3.2, "fw-conduit")
    person("fw-marco-west", "marco", -6.5, 3.0, "fw-ladder")
    person("fw-marco-conduit", "marco", 0.75, -3.3, "fw-conduit")  # clear of the lanyard
    # The bundle Hector wants fetched: a short stack of rebar right at the open edge.
    L.box("fw-bundle", (3.6, 0, 5.55), [1.8, 0.12, 0.28], color=[0.35, 0.2, 0.12])
    people = ["fw-bundle", "fw-hector-gang", "fw-hector-edge", "fw-hector-ladder", "fw-hector-mid", "fw-marco-west", "fw-marco-conduit"]
    L.hidden(*people)

    L.beat("fw-reset", hide=people)
    L.beat("fw-harness", show=["fw-hector-gang"], stand="fw-gang")
    L.beat("fw-edge", show=["fw-hector-edge", "fw-bundle"], stand="fw-edge")
    L.beat("fw-slip", show=["fw-hector-edge", "fw-bundle"], stand="fw-edge", sfx="ui-whoosh")
    L.beat("fw-toe", show=["fw-marco-west"], stand="fw-ladder")
    L.beat("fw-ladder", show=["fw-hector-ladder"], stand="fw-ladder")
    L.beat("fw-conduit", show=["fw-marco-conduit"], stand="fw-conduit")
    # Marco's near miss: he's off the column and Hector has come over to ask.
    L.beat("fw-seen", show=["fw-hector-mid"], stand="fw-conduit", sfx="ui-whoosh")

    L.pictures(
        "roleplay/dani", "roleplay/foreman", "roleplay/marco",
        "roleplay/card-check-harness", "roleplay/card-stop-ask", "roleplay/card-reach-edge",
        "roleplay/card-guardrail", "roleplay/card-tell-foreman", "roleplay/card-stop-hand",
        "roleplay/card-ignore", "roleplay/card-ladder-good", "roleplay/card-ladder-short",
        "roleplay/card-rail-tieoff",
    )


if __name__ == "__main__":
    edge_work().write("edge-work")
    scaffold().write("scaffold-inspection")
