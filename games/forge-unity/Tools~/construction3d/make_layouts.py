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
    return L


if __name__ == "__main__":
    edge_work().write("edge-work")
