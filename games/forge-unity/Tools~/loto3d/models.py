"""The machines in the Lockout Breakout 3D bay (modelled with Fable 5.2's help).

An end-of-line packaging cell, built from primitives at real dimensions (metres):

    case packer CP-3 ......... middle of the bay, guarded, with the jammed case inside
    infeed conveyor .......... feeds it from the learner's left; its motor is the unlisted load
    operator station ......... pedestal in front of the packer's left corner
    case elevator ............ outfeed lift on the right, held up by a hydraulic cylinder
    accumulator .............. stored hydraulic pressure beside the elevator
    main disconnect .......... far wall, left; feeds the packer through the cable tray
    HPU disconnect + HPU ..... far wall, right, and the power unit on the floor in front of it
    air drop ................. on the building column, right: valve, FRL, gauge, bleed
    sub-panel MP-2 ........... left wall; the feed the posted procedure forgot

make_layout.py calls build() for the parts and reads STATES for the poses its beats
move pivots to. Every id named in make_layout's SPOTS, beats() and HIDDEN lives here.

How parts are written: each machine is a Kit. Parts are placed by their centre (or
by the middle of their base for things that stand on something), and anything that
moves is drawn in its pivot's *rest* pose (rotation 0) and then turned to the pose
the bay starts in, so a lever is always "a bar pointing up" in the code, whichever
way it ends up pointing in the room. Kit.world() converts to the layout's schema
(box pos = bottom centre before rotation; Unity Euler angles, applied z, x, then y).

Unity coordinates: y up, the learner looks toward +z, +x is their right.
"""

from __future__ import annotations

import math

# --------------------------------------------------------------------------- poses

# A flange-mounted disconnect handle throws about 100 degrees: up and out is ON,
# down and out is OFF. Angles are about the hinge's x axis, from "straight out".
HANDLE_ON, HANDLE_OFF = 50.0, -50.0
MP_YAW = -90.0  # the sub-panel hangs on the left wall, so it faces +x


def dial(value: float, full_scale: float) -> float:
    """Needle angle for a 270-degree gauge: zero lower-left (135), full scale lower-right (-135)."""
    return 135.0 - 270.0 * value / full_scale


ELEVATOR_UP = [2.3, 1.6, 1.0]  # carriage pivot = middle of the plate's top face
JAM = [-0.6, 0.9, 1.0]  # the jammed case sits on the lane inside the packer (belt top 0.9)

STATES: dict = {
    "disc-handle": {"on": [HANDLE_ON, 0, 0], "off": [HANDLE_OFF, 0, 0]},
    "hpud-handle": {"on": [HANDLE_ON, 0, 0], "off": [HANDLE_OFF, 0, 0]},
    "mp-handle": {"on": [HANDLE_ON, MP_YAW, 0], "off": [HANDLE_OFF, MP_YAW, 0]},
    # Quarter-turn ball valve: lever along the pipe is open, across it is closed.
    "air-handle": {"open": [0, 0, 0], "closed": [0, 0, 90]},
    # The bleed valve sits on a vertical stub: lever across (level) is shut, down the stub is open.
    "air-bleed": {"closed": [0, 0, 0], "open": [0, 0, -90]},
    "air-needle": {"zero": [0, 0, dial(0, 160)], "line": [0, 0, round(dial(90, 160), 2)]},
    "acc-needle": {"zero": [0, 0, dial(0, 3000)], "charged": [0, 0, round(dial(900, 3000), 2)]},
    # Down = resting on the bottom stops. Drop = the 15 cm jolt of the near miss.
    "el-carriage": {"up": ELEVATOR_UP, "down": [2.3, 0.35, 1.0], "drop": [2.3, 1.45, 1.0]},
    # Lurch = shoved 15 cm downstream (+x), as if someone restarted the infeed.
    "cp-jam": {"rest": JAM, "lurch": [round(JAM[0] + 0.15, 3), JAM[1], JAM[2]]},
}

# ----------------------------------------------------------------------- materials


def paint(r: float, g: float, b: float, smooth: float = 0.35, metal: float = 0.0) -> dict:
    return {"color": [r, g, b], "smooth": smooth, "metal": metal}


MACHINE = paint(0.84, 0.86, 0.84, 0.45)  # RAL 7035 light grey machine enamel
PANEL = paint(0.78, 0.80, 0.79, 0.4)  # access panels, a shade darker so the seams read
ENCLOSURE = paint(0.56, 0.60, 0.60, 0.4)  # ANSI 61 grey electrical enclosures
FRAME = paint(0.20, 0.22, 0.25, 0.35)  # dark frame paint
BLACK = paint(0.05, 0.05, 0.06, 0.3)  # rubber, hose, plastic knobs
YELLOW = paint(0.98, 0.76, 0.07, 0.4)  # safety yellow, matches the drawn guard frames
RED = paint(0.80, 0.09, 0.08, 0.45)
GREEN = paint(0.12, 0.55, 0.25, 0.45)
AMBER = paint(0.85, 0.50, 0.08, 0.5)
STAINLESS = paint(0.78, 0.79, 0.80, 0.65, 0.6)
GALV = paint(0.70, 0.72, 0.73, 0.5, 0.5)  # galvanised conduit, strut and tray
CHROME = paint(0.88, 0.89, 0.90, 0.85, 0.8)  # cylinder rods
ALUMINIUM = paint(0.74, 0.75, 0.76, 0.55, 0.5)
BRASS = paint(0.74, 0.58, 0.26, 0.6, 0.6)
STRUCTURAL = paint(0.40, 0.43, 0.45, 0.25)  # building steel
AIR_BLUE = paint(0.10, 0.38, 0.74, 0.5)  # compressed-air pipe is blue in most plants
HYD_BLUE = paint(0.08, 0.24, 0.47, 0.5)  # the power unit's tank
MOTOR = paint(0.22, 0.30, 0.36, 0.4)
BOWL = paint(0.62, 0.74, 0.80, 0.8)  # polycarbonate filter bowl
CABLE_ORANGE = paint(0.90, 0.42, 0.08, 0.4)
GLOW_ORANGE = [1.0, 0.45, 0.05, 2.0]  # r, g, b, strength (HDR for the bake)

CASE = "cardboard_box_01"  # Poly Haven: 0.39 wide, 0.34 tall, 0.52 long (long way is z)

# ------------------------------------------------------------------------ rotation
# Unity turns a part about z, then x, then y, so its matrix is Ry * Rx * Rz.


def _matrix(rot) -> list:
    rx, ry, rz = (math.radians(a) for a in rot)
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    return [
        [cy * cz + sy * sx * sz, -cy * sz + sy * sx * cz, sy * cx],
        [cx * sz, cx * cz, -sx],
        [-sy * cz + cy * sx * sz, sy * sz + cy * sx * cz, cy * cx],
    ]


def _euler(m) -> list:
    """Back from a matrix to Unity's (x, y, z) degrees."""
    sx = max(-1.0, min(1.0, -m[1][2]))
    if abs(sx) < 0.99999:
        angles = (math.asin(sx), math.atan2(m[0][2], m[2][2]), math.atan2(m[1][0], m[1][1]))
    else:  # looking straight up or down: fold everything into y
        angles = (math.asin(sx), math.atan2(-m[2][0], m[0][0]), 0.0)
    return [round(math.degrees(a), 3) + 0.0 for a in angles]


def _mul(a, b) -> list:
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _apply(m, v) -> list:
    return [sum(m[i][k] * v[k] for k in range(3)) for i in range(3)]


def _turn(part: dict, m, about, to=None) -> None:
    """Turn one part by matrix m about a point (and carry it to a new origin)."""
    to = about if to is None else to
    rel = [part["c"][i] - about[i] for i in range(3)]
    part["c"] = [to[i] + v for i, v in enumerate(_apply(m, rel))]
    part["rot"] = _euler(_mul(m, _matrix(part["rot"])))


def _aim(a, b):
    """Length and rotation that lay a part's y axis from point a to point b."""
    d = [b[i] - a[i] for i in range(3)]
    length = math.sqrt(sum(v * v for v in d))
    rx = math.degrees(math.acos(max(-1.0, min(1.0, d[1] / length))))
    ry = math.degrees(math.atan2(d[0], d[2])) if abs(d[0]) + abs(d[2]) > 1e-9 else 0.0
    return length, (rx, ry, 0.0)


AXIS = {"y": (0, 0, 0), "x": (0, 0, 90), "z": (90, 0, 0)}  # which way a cylinder lies

# ----------------------------------------------------------------------------- kit


class Kit:
    """The parts of one machine. Unnamed parts get ids like 'cp-017'."""

    def __init__(self, prefix: str):
        self.prefix = prefix
        self.parts: list[dict] = []
        self.moving: list[tuple[dict, "Kit"]] = []
        self._count = 0

    def _add(self, kind: str, id: str | None, **fields) -> dict:
        if id is None:
            self._count += 1
            id = f"{self.prefix}-{self._count:03d}"
        part = {"kind": kind, "id": id, **fields}
        self.parts.append(part)
        return part

    # -- solids

    def box(self, size, base, mat, id=None, rot=(0, 0, 0), glow=None):
        """A box standing on `base` = (x, y of its underside, z)."""
        centre = [base[0], base[1] + size[1] / 2, base[2]]
        return self.block(size, centre, mat, id, rot, glow)

    def block(self, size, centre, mat, id=None, rot=(0, 0, 0), glow=None, shape=None):
        """A box by its centre."""
        return self._add("box", id, size=list(size), c=list(centre), rot=list(rot), mat=mat, glow=glow, shape=shape)

    def cyl(self, d, length, centre, mat, axis="y", id=None, oval=None):
        """A round part by its centre, lying along x, y or z. oval = its other width."""
        return self.block([d, length, oval or d], centre, mat, id, AXIS[axis], shape="cylinder")

    def tube(self, a, b, d, mat, id=None):
        """A pipe, rod or hose straight from a to b."""
        length, rot = _aim(a, b)
        centre = [(a[i] + b[i]) / 2 for i in range(3)]
        return self.block([d, length, d], centre, mat, id, rot, shape="cylinder")

    def run(self, points, d, mat, joint="fitting"):
        """Pipe through a list of points. Rigid pipe and conduit get a boxy fitting at
        each bend (a conduit body or elbow); hose gets a round knuckle so it reads as bent."""
        for a, b in zip(points, points[1:]):
            self.tube(a, b, d, mat)
        for before, p, after in zip(points, points[1:], points[2:]):
            if joint == "fitting":
                self.block([d * 1.35] * 3, p, mat)
            else:
                u = [p[i] - before[i] for i in range(3)]
                v = [after[i] - p[i] for i in range(3)]
                n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
                size = math.sqrt(sum(x * x for x in n)) or 1.0
                half = [x / size * d / 2 for x in n]
                self.tube([p[i] - half[i] for i in range(3)], [p[i] + half[i] for i in range(3)], d, mat)

    # -- flat art and scanned props

    def decal(self, id, tex, centre, size, facing=180.0, cutout=False, floor=False):
        """Drawn art on a flat quad. facing 180 = seen from the learner's side (-z)."""
        return self._add("decal", id, tex=tex, c=list(centre), size=list(size), rot=[0, facing, 0], cutout=cutout, floor=floor)

    def prop(self, id, model, base, yaw=0.0):
        return self._add("prop", id, model=model, c=list(base), rot=[0, yaw, 0])

    # -- things that move

    def pivot(self, id, pos, start=(0, 0, 0)) -> "Kit":
        """A hinge. Draw what hangs on it in the returned kit as if the hinge were at
        rotation 0; the parts are turned to `start`, the pose the bay opens in."""
        hung = Kit(f"{id}-part")
        self.moving.append(({"id": id, "c": list(pos), "rot": list(start)}, hung))
        return hung

    # -- out to the layout

    def world(self, origin=(0, 0, 0), yaw=0.0) -> dict:
        """Everything in room coordinates, in the layout's schema. `origin` and `yaw`
        place a kit that was drawn in its own frame (the wall-mounted enclosures)."""
        parts = [dict(p) for p in self.parts]
        pivots = []
        for pivot, hung in self.moving:
            m = _matrix(pivot["rot"])
            for p in hung.parts:
                p = dict(p, parent=pivot["id"])
                _turn(p, m, pivot["c"])
                parts.append(p)
            pivots.append(dict(pivot, kind="pivot"))
        place = _matrix([0, yaw, 0])
        out = {"pivots": [], "boxes": [], "decals": [], "props": []}
        for p in parts + pivots:
            _turn(p, place, [0, 0, 0], list(origin))
            out[{"box": "boxes", "decal": "decals", "prop": "props", "pivot": "pivots"}[p["kind"]]].append(_schema(p))
        return out


def _r(values) -> list:
    return [round(v, 4) + 0.0 for v in values]


def _schema(p: dict) -> dict:
    """One part as the Unity builder and the three.js preview read it."""
    rx, ry, rz = p["rot"]
    if p["kind"] == "pivot":
        return {"id": p["id"], "pos": _r(p["c"]), "rot": _r(p["rot"])}
    if p["kind"] == "box":
        c, size = p["c"], p["size"]
        out = {"id": p["id"], "size": _r(size), "pos": _r([c[0], c[1] - size[1] / 2, c[2]]), **p["mat"]}
        out.update({k: round(v, 3) for k, v in (("rotX", rx), ("rotY", ry), ("rotZ", rz)) if abs(v) > 1e-6})
        if p["shape"]:
            out["shape"] = p["shape"]
        if p["glow"]:
            out["glow"] = p["glow"]
    else:
        # Quads and scans only turn about y in the builder: they can ride a pivot that
        # slides (the elevator, the jam) but not one that tips.
        assert abs(rx) < 1e-6 and abs(rz) < 1e-6, f"{p['id']} can only turn about y"
        if p["kind"] == "decal":
            out = {"id": p["id"], "tex": p["tex"], "pos": _r(p["c"]), "rotY": round(ry, 3), "size": _r(p["size"])}
            out.update({k: True for k in ("cutout", "floor") if p[k]})
        else:
            out = {"id": p["id"], "model": p["model"], "pos": _r(p["c"]), "rotY": round(ry, 3)}
    if p.get("parent"):
        out["parent"] = p["parent"]
    return out


# ------------------------------------------------------------------ shared details


def gauge(kit: Kit, name: str, tex: str, centre, d: float, start: float) -> None:
    """A dial gauge facing the learner: case, drawn face `<name>-gauge` and a needle on
    pivot `<name>-needle`. The needle is a thin red bar, not a quad, so it can swing."""
    x, y, z = centre  # centre of the glass
    kit.cyl(d * 1.08, 0.035, [x, y, z + 0.0185], BLACK, "z")
    kit.decal(f"{name}-gauge", tex, [x, y, z - 0.003], [d, d], cutout=True)
    needle = kit.pivot(f"{name}-needle", [x, y, z - 0.006], start=(0, 0, start))
    reach = d * 0.39  # stops just short of the numbers
    needle.block([d * 0.04, reach + d * 0.09, 0.002], [x, y + (reach - d * 0.09) / 2, z - 0.006], RED)
    needle.cyl(d * 0.11, 0.004, [x, y, z - 0.007], BLACK, "z")


def guard(kit: Kit, id: str, centre, size, facing: float) -> None:
    """A welded-wire guard panel. Quads are one-sided, so each panel is drawn twice,
    back to back, and the mesh is there whichever side you look through it from."""
    kit.decal(id, "loto-guard-mesh", centre, size, facing, cutout=True)
    kit.decal(f"{id}-in", "loto-guard-mesh", centre, size, facing + 180, cutout=True)


def lock_and_tag(kit: Kit, name: str, hang, lock: str, tag: str, side: float = -1.0, z: float = 0.0) -> None:
    """A padlock hanging from `hang` (where its shackle passes through the hasp) and its
    danger tag tied beside it. Real sizes: a 45 mm safety padlock is about 60 x 94 mm
    shackle and all, a danger tag 75 x 140 mm."""
    x, y, _ = hang
    kit.decal(f"{name}-lock", lock, [x, y - 0.035, z], [0.06, 0.094], cutout=True)
    kit.decal(f"{name}-tag", tag, [x + side * 0.03, y - 0.135, z - 0.004], [0.075, 0.14], cutout=True)


def strap(kit: Kit, at, d: float, axis: str) -> None:
    """A one-hole conduit strap: a band a little fatter than the pipe it holds."""
    kit.cyl(d * 1.25, 0.02, at, GALV, axis)


# --------------------------------------------------------------------- case packer

CP_X, CP_Z0, CP_Z1 = 1.5, 0.2, 1.8  # footprint: x -1.5..1.5, z 0.2..1.8
DECK, GUARD_TOP = 0.75, 2.0  # machine deck and the top of the guard panels
BELT = 0.9  # conveying height through the whole line
LANE_Z = 1.0  # centre line of the infeed lane
CABINET_X = -1.1  # the packer's own control cabinet, on its back; the tray drops into it


def case_packer() -> Kit:
    k = Kit("cp")
    mid_z = (CP_Z0 + CP_Z1) / 2
    front = CP_Z0 + 0.02  # the base sits 20 mm inside the guard posts

    # Base: a welded frame on levelling feet with sheet-metal skirts, deck at 0.75 m.
    for x in (-1.4, 0.0, 1.4):
        for z in (CP_Z0 + 0.1, CP_Z1 - 0.1):
            k.cyl(0.07, 0.06, [x, 0.03, z], BLACK)
    k.box([2.98, 0.1, 1.58], [0, 0.06, mid_z], FRAME)
    k.box([2.96, 0.59, 1.56], [0, 0.16, mid_z], MACHINE)
    k.box([3.0, 0.012, 1.6], [0, DECK, mid_z], STAINLESS)
    # Two lift-off access panels across the front, each with a pull handle.
    for x in (-0.72, 0.72):
        k.box([1.3, 0.5, 0.008], [x, 0.2, front - 0.004], PANEL)
        k.block([0.12, 0.02, 0.02], [x - 0.5, 0.6, front - 0.018], BLACK)
    # The energy control procedure is posted where you stand to clear a jam.
    k.block([0.33, 0.43, 0.006], [0.8, 0.45, front - 0.011], BLACK)
    k.decal("cp-procedure", "loto-procedure-card", [0.8, 0.45, front - 0.017], [0.3, 0.4])
    k.block([0.16, 0.05, 0.003], [-0.25, 0.6, front - 0.01], STAINLESS)  # maker's nameplate

    # Guard frame: 60 mm yellow posts at the corners and mid-span, tied by a top rail.
    post_xs = (-CP_X + 0.03, 0.01, CP_X - 0.03)
    for x in post_xs:
        for z in (CP_Z0 + 0.03, CP_Z1 - 0.03):
            k.box([0.06, GUARD_TOP + 0.06 - DECK, 0.06], [x, DECK, z], YELLOW)
    for z in (CP_Z0 + 0.03, CP_Z1 - 0.03):
        k.box([3.0, 0.06, 0.06], [0, GUARD_TOP, z], YELLOW)
    for x in (-CP_X + 0.03, CP_X - 0.03):
        k.box([0.06, 0.06, 1.48], [x, GUARD_TOP, mid_z], YELLOW)

    # Guard panels, deck to top rail. The front left one is the interlocked door.
    tall, mid_y = GUARD_TOP - DECK, (GUARD_TOP + DECK) / 2
    door_z = CP_Z0 + 0.012
    hinge_x, door_w = -1.42, 1.4
    k.decal("cp-guard-door", "loto-guard-door", [hinge_x + door_w / 2, mid_y, door_z], [door_w, tall], cutout=True)
    # The same door swung 70 degrees open on its left hinge. A 1.4 m door comes out as
    # far as the Panel stand, so this quad shows its inner face only (plain mesh: the
    # sign is on the outside). From the aisle you see the door standing open; from the
    # Panel stand and the guard close-up, which look from outside the door, it is out
    # of the picture and the jam is in plain view instead of behind a wall of mesh.
    swing = math.radians(70)
    k.decal(
        "cp-guard-door-open", "loto-guard-mesh",
        [hinge_x + door_w / 2 * math.cos(swing), mid_y, door_z - door_w / 2 * math.sin(swing)],
        [door_w, tall], facing=70, cutout=True,
    )
    for y in (1.0, 1.75):  # hinge barrels on the corner post
        k.cyl(0.022, 0.09, [hinge_x - 0.012, y, CP_Z0 - 0.008], FRAME)
    guard(k, "cp-guard-front", [0.74, mid_y, door_z], [1.4, tall], 180)
    for i, x in enumerate((-0.73, 0.74)):
        guard(k, f"cp-guard-back-{i}", [x, mid_y, CP_Z1 - 0.012], [1.4, tall], 0)
    # Side guards leave a 0.6 x 0.5 m tunnel where cases come in (left) and go out (right).
    tunnel_top = DECK + 0.5
    for name, x, facing in (("left", -CP_X + 0.012, -90), ("right", CP_X - 0.012, 90)):
        guard(k, f"cp-guard-{name}-top", [x, (GUARD_TOP + tunnel_top) / 2, mid_z], [1.48, GUARD_TOP - tunnel_top], facing)
        for j, z in enumerate((0.48, 1.52)):
            guard(k, f"cp-guard-{name}-{j}", [x, DECK + 0.25, z], [0.44, 0.5], facing)

    # Door interlock: a red safety switch on the latch post, cabled up into the top rail.
    k.block([0.045, 0.11, 0.04], [0.01, 1.55, CP_Z0 - 0.02], RED, id="cp-interlock")
    k.cyl(0.02, 0.025, [0.01, 1.617, CP_Z0 - 0.02], BLACK)
    k.tube([0.01, 1.63, CP_Z0 - 0.02], [0.01, GUARD_TOP, CP_Z0 - 0.02], 0.012, BLACK)

    # Inside: the infeed lane runs straight through at conveying height.
    k.box([3.0, BELT - 0.008 - DECK - 0.012, 0.5], [0, DECK + 0.012, LANE_Z], FRAME)
    k.decal("cp-lane-belt", "loto-belt", [0, BELT - 0.004, LANE_Z], [3.0, 0.42], facing=0, floor=True)
    # Guide rails start past the door: the case that skewed caught the end of the rail.
    for z in (LANE_Z - 0.225, LANE_Z + 0.225):
        k.block([1.55, 0.02, 0.012], [0.725, BELT + 0.07, z], STAINLESS)
        for x in (0.0, 0.7, 1.4):
            k.box([0.014, 0.08, 0.014], [x, BELT - 0.008, z + (0.012 if z > LANE_Z else -0.012)], STAINLESS)
    jam = k.pivot("cp-jam", JAM)
    jam.prop("cp-jam-case", CASE, JAM, yaw=57)  # should lie at 90: it's slewed across the lane
    jam.prop("cp-jam-case-2", CASE, [JAM[0] - 0.5, BELT, LANE_Z + 0.03], yaw=106)  # and the next one has run into it
    k.prop("cp-case-load", CASE, [0.55, BELT, LANE_Z], yaw=90)  # a good case at the loading station

    # Pneumatic pusher: a 63 mm bore cylinder on a back bracket shoves product sideways
    # into the waiting case. This is the air-powered motion the air drop feeds.
    px, py = 0.55, BELT + 0.17
    k.block([0.3, 0.34, 0.02], [px, py, 1.72], FRAME)
    k.cyl(0.075, 0.3, [px, py, 1.55], ALUMINIUM, "z")
    for z in (1.39, 1.71):
        k.block([0.09, 0.09, 0.03], [px, py, z], ALUMINIUM)
    k.cyl(0.025, 0.1, [px, py, 1.33], CHROME, "z")
    k.block([0.4, 0.26, 0.015], [px, py - 0.01, 1.275], STAINLESS)
    # Solenoid valve bank on the back rail, with the two air lines down to the cylinder.
    k.block([0.26, 0.09, 0.07], [px, 1.9, 1.71], FRAME)
    for dx in (-0.08, 0.0, 0.08):
        k.block([0.035, 0.05, 0.05], [px + dx, 1.83, 1.71], BLACK)
    for z, dx in ((1.39, -0.03), (1.71, 0.03)):
        k.tube([px + dx, py + 0.045, z], [px + dx, 1.855, 1.68], 0.01, AIR_BLUE)

    # Case sealer: a tape head hung over the lane just before the outfeed.
    k.box([0.06, 0.06, 1.48], [1.1, GUARD_TOP, mid_z], YELLOW)
    for z in (LANE_Z - 0.12, LANE_Z + 0.12):
        k.tube([1.1, 1.52, z], [1.1, GUARD_TOP, z], 0.02, STAINLESS)
    k.block([0.22, 0.22, 0.32], [1.1, 1.41, LANE_Z], FRAME)
    k.cyl(0.16, 0.055, [1.1, 1.6, LANE_Z - 0.2], paint(0.72, 0.55, 0.36), "z")  # roll of case tape

    # Outfeed: three idler rollers carry the sealed case out to the elevator.
    k.block([0.33, 0.09, 0.5], [1.665, BELT - 0.075, LANE_Z], FRAME)
    for x in (1.56, 1.665, 1.77):
        k.cyl(0.05, 0.44, [x, BELT - 0.025, LANE_Z], STAINLESS, "z")

    # Control cabinet on the back: where the main disconnect's feed lands.
    k.box([0.6, 1.0, 0.2], [CABINET_X, 0.85, CP_Z1 + 0.1], ENCLOSURE)
    k.box([0.54, 0.94, 0.012], [CABINET_X, 0.88, CP_Z1 + 0.206], ENCLOSURE)
    k.cyl(0.03, 0.014, [CABINET_X - 0.22, 1.35, CP_Z1 + 0.218], BLACK, "z")
    k.block([0.08, 0.06, 0.003], [CABINET_X, 1.6, CP_Z1 + 0.214], YELLOW)  # arc-flash label

    # Stack light on the front right corner (unlit: its lamps don't track the run state).
    k.cyl(0.02, 0.18, [1.47, GUARD_TOP + 0.15, CP_Z0 + 0.03], FRAME)
    for i, colour in enumerate((GREEN, AMBER, RED)):
        k.cyl(0.06, 0.06, [1.47, GUARD_TOP + 0.27 + 0.06 * i, CP_Z0 + 0.03], colour)
    k.cyl(0.065, 0.015, [1.47, GUARD_TOP + 0.427, CP_Z0 + 0.03], BLACK)
    return k


# ----------------------------------------------------------------- infeed conveyor

CV_X0, CV_X1 = -3.9, -1.5  # runs from the upstream line into the packer's left side
MOTOR_AT = [-3.8, 0.645, 0.685]  # gearmotor hangs off the drive roller, on the aisle side
MOTOR_BOX = [-3.8, 0.66, 0.585]  # its terminal box: where the MP-2 conduit lands


def infeed_conveyor() -> Kit:
    k = Kit("cv")
    length, mid = CV_X1 - CV_X0, (CV_X0 + CV_X1) / 2
    # Bed: two formed side channels, a slider bed between them and the belt on top.
    for z in (LANE_Z - 0.235, LANE_Z + 0.235):
        k.box([length, 0.12, 0.03], [mid, BELT - 0.12, z], MACHINE)
        k.block([length - 0.1, 0.025, 0.01], [mid, BELT + 0.075, z], STAINLESS)  # guide rail
        for x in (-3.7, -3.0, -2.3, -1.65):
            k.box([0.015, 0.09, 0.015], [x, BELT, z], STAINLESS)
    k.box([length, 0.055, 0.44], [mid, BELT - 0.063, LANE_Z], FRAME)
    k.decal("cv-belt", "loto-belt", [mid, BELT - 0.004, LANE_Z], [length - 0.04, 0.42], facing=0, floor=True)
    k.cyl(0.11, 0.44, [CV_X0 + 0.04, BELT - 0.062, LANE_Z], BLACK, "z")  # drive roller
    # Two H-stands on bolted-down feet.
    for x in (-3.55, -2.0):
        for z in (LANE_Z - 0.22, LANE_Z + 0.22):
            k.box([0.05, BELT - 0.12, 0.05], [x, 0, z], MACHINE)
            k.box([0.11, 0.01, 0.11], [x, 0, z], FRAME)
        k.block([0.04, 0.04, 0.4], [x, 0.3, LANE_Z], MACHINE)
    # Right-angle gearmotor: the gearbox is on the drive shaft, the motor hangs below it.
    mx, my, mz = MOTOR_AT
    k.block([0.14, 0.15, 0.13], [mx, BELT - 0.06, mz], MOTOR)
    k.cyl(0.15, 0.24, MOTOR_AT, MOTOR, id="cv-motor")
    k.cyl(0.156, 0.05, [mx, my - 0.145, mz], BLACK)  # fan cowl
    k.block([0.09, 0.08, 0.05], MOTOR_BOX, MOTOR)
    # Photo-eye that counts cases into the packer.
    k.block([0.03, 0.05, 0.03], [-1.75, BELT + 0.12, LANE_Z - 0.25], BLACK)
    k.cyl(0.012, 0.004, [-1.75, BELT + 0.12, LANE_Z - 0.233], AMBER, "z")
    # Product on the belt, queued behind the jam.
    k.prop("cv-case-1", CASE, [-3.1, BELT, LANE_Z], yaw=90)
    k.prop("cv-case-2", CASE, [-2.2, BELT, LANE_Z + 0.01], yaw=87)
    return k


# ---------------------------------------------------------------- operator station


def operator_station() -> Kit:
    k = Kit("op")
    x, z = -1.9, 0.0
    k.box([0.3, 0.012, 0.25], [x, 0, z], FRAME)
    k.box([0.08, 0.9, 0.08], [x, 0.012, z], MACHINE)
    k.box([0.4, 0.32, 0.18], [x, 0.9, z], ENCLOSURE, id="op-box")
    face_z, face_y = z - 0.09, 1.06
    k.decal("op-face", "loto-panel-face", [x, face_y, face_z - 0.003], [0.38, 0.30])
    # The drawn face is 380 x 300 px at 1 mm per px. Measured off the art: STOP is 90 mm
    # left of centre, START 85 mm right and 5 mm low, the RUN lamp 74 mm above START.
    k.decal("op-lamp", "loto-lamp-run", [x + 0.085, face_y + 0.074, face_z - 0.006], [0.05, 0.05], cutout=True)
    k.cyl(0.03, 0.02, [x - 0.09, face_y, face_z - 0.01], BLACK, "z")
    k.cyl(0.08, 0.022, [x - 0.09, face_y, face_z - 0.03], RED, "z")  # mushroom-head stop
    k.cyl(0.07, 0.012, [x + 0.085, face_y - 0.005, face_z - 0.006], GREEN, "z")  # flush start
    # Its cable runs to the packer in flexible conduit along the floor.
    k.run([[x, 0.03, z + 0.04], [x, 0.03, 0.4], [-CP_X + 0.02, 0.03, 0.4]], 0.025, BLACK, joint="knuckle")
    return k


# ------------------------------------------------------------------- case elevator

EL_X, MAST_Z = 2.3, 1.30  # mast centre line; the carriage rides in front of it
MAST_TOP = 2.85
CYL_PORT = [EL_X + 0.06, 0.11, MAST_Z + 0.03]  # hose port at the foot of the lift cylinder


def case_elevator() -> Kit:
    k = Kit("el")
    k.box([1.0, 0.015, 0.9], [EL_X, 0, 1.0], FRAME)
    for x in (EL_X - 0.44, EL_X + 0.44):
        for z in (0.62, 1.38):
            k.cyl(0.03, 0.02, [x, 0.025, z], GALV)  # anchor bolts
    # Mast: two 80 x 100 channels tied across the top.
    for name, x in (("l", EL_X - 0.41), ("r", EL_X + 0.41)):
        k.box([0.08, MAST_TOP, 0.10], [x, 0.015, MAST_Z], MACHINE, id=f"el-mast-{name}")
    k.box([0.9, 0.1, 0.1], [EL_X, MAST_TOP + 0.015, MAST_Z], MACHINE)
    # Single-acting lift cylinder between the channels: 1.25 m stroke, so a 1.27 m barrel.
    # Oil holds the carriage up; let it out and gravity brings the load down.
    k.box([0.14, 0.05, 0.14], [EL_X, 0.015, MAST_Z], FRAME)
    k.cyl(0.09, 1.27, [EL_X, 0.065 + 0.635, MAST_Z], BLACK, id="el-cyl")
    k.cyl(0.1, 0.04, [EL_X, 1.355, MAST_Z], GALV)  # gland nut
    k.block([0.04, 0.04, 0.04], [EL_X + 0.05, 0.11, MAST_Z], GALV)
    # Bottom stops the carriage arms land on.
    for x in (EL_X - 0.28, EL_X + 0.28):
        k.cyl(0.06, 0.215, [x, 0.015 + 0.1075, 0.8], YELLOW)
        k.cyl(0.065, 0.03, [x, 0.245, 0.8], BLACK)

    # Carriage, drawn raised (plate top 1.6 m). An L: a tall back frame guided on the
    # mast and a plate cantilevered forward. The rod pushes on the frame's top bar,
    # which is why the frame is taller than the barrel.
    c = k.pivot("el-carriage", ELEVATOR_UP)
    top = ELEVATOR_UP[1]
    c.box([0.70, 0.03, 0.56], [EL_X, top - 0.03, 0.96], STAINLESS, id="el-plate")
    arm_y = top - 0.09
    for x in (EL_X - 0.28, EL_X + 0.28):
        c.box([0.05, 0.06, 0.56], [x, arm_y, 0.96], YELLOW)
    frame_z, bar_y = MAST_Z - 0.085, arm_y + 1.12
    for x in (EL_X - 0.3, EL_X + 0.3):
        c.box([0.05, 1.17, 0.04], [x, arm_y, frame_z], YELLOW)
        for y in (arm_y + 0.1, bar_y - 0.05):  # guide rollers running in the channels
            c.cyl(0.06, 0.04, [x + (0.045 if x > EL_X else -0.045), y, MAST_Z - 0.03], BLACK, "x")
    for y in (arm_y, arm_y + 0.56, bar_y):
        c.box([0.55, 0.05, 0.04], [EL_X, y, frame_z], YELLOW)
    c.box([0.12, 0.05, 0.16], [EL_X, bar_y, MAST_Z - 0.025], YELLOW)  # rod-end bracket
    c.cyl(0.045, 1.33, [EL_X, bar_y - 0.665, MAST_Z], CHROME)  # the rod: slides into the barrel
    c.prop("el-case", CASE, [EL_X, top, 0.96], yaw=90)
    return k


# --------------------------------------------------------------------- accumulator

ACC_X, ACC_Z = 3.05, 1.5
ACC_BLOCK_Y = 0.15  # centre of the safety block the hoses screw into


def accumulator() -> Kit:
    """A 10-litre bladder accumulator on a floor stand: nitrogen on top of the oil keeps
    the circuit at pressure after the pump stops, which is the whole point of the step."""
    k = Kit("acc")
    x, z = ACC_X, ACC_Z
    k.box([0.3, 0.012, 0.34], [x, 0, z + 0.04], FRAME)
    k.box([0.06, 0.95, 0.05], [x, 0.012, z + 0.145], FRAME)  # stand post behind the bottle
    k.box([0.2, 0.025, 0.24], [x, 0.245, z + 0.02], FRAME)  # saddle the bottle sits in
    # Shell: forged steel, 220 mm across, with stepped ends standing in for the domes.
    k.cyl(0.22, 0.56, [x, 0.64, z], paint(0.13, 0.14, 0.16, 0.6), id="acc-shell")
    for y, d, h in ((0.335, 0.17, 0.05), (0.29, 0.10, 0.04), (0.945, 0.17, 0.05), (0.985, 0.10, 0.03)):
        k.cyl(d, h, [x, y, z], paint(0.13, 0.14, 0.16, 0.6))
    k.cyl(0.04, 0.05, [x, 1.025, z], RED)  # gas valve guard
    for y in (0.45, 0.83):  # clamp bands to the post
        k.cyl(0.232, 0.03, [x, y, z], GALV)
    k.cyl(0.224, 0.04, [x, 0.89, z], YELLOW)  # nitrogen pre-charge band
    # Safety block under the oil port: isolation, relief and the manual bleed valve.
    k.cyl(0.05, 0.07, [x, 0.235, z], GALV)
    k.block([0.12, 0.1, 0.12], [x, ACC_BLOCK_Y, z], GALV)
    k.cyl(0.045, 0.03, [x + 0.02, ACC_BLOCK_Y, z - 0.075], RED, "z")  # bleed-down knob
    # The gauge is piped up the front of the bottle to where it can be read standing.
    gz = z - 0.155
    # Its line climbs beside the bottle so it doesn't cross the nameplate.
    side = x - 0.13
    k.run([[x - 0.06, ACC_BLOCK_Y, z - 0.03], [side, ACC_BLOCK_Y, z - 0.03], [side, ACC_BLOCK_Y, gz + 0.025], [side, 0.74, gz + 0.025], [x - 0.07, 0.74, gz + 0.025]], 0.012, GALV)
    gauge(k, "acc", "loto-gauge-acc", [x, 0.74, gz], 0.14, STATES["acc-needle"]["zero"][2])
    k.block([0.21, 0.07, 0.004], [x, 0.53, z - 0.114], STAINLESS)
    k.decal("acc-label", "loto-label-acc", [x, 0.53, z - 0.119], [0.2, 0.062])
    return k


# --------------------------------------------------------------------- disconnects


def disconnect(prefix: str, label: str, w: float = 0.40, h: float = 0.60, depth: float = 0.20, mid_y: float = 1.4) -> Kit:
    """A flange-mount disconnect enclosure, drawn in its own frame: the wall is the
    plane z = 0, the box hangs centred on x = 0 and its front faces -z. Used for the
    main disconnect, the HPU disconnect and sub-panel MP-2 (Kit.world turns that one
    onto the left wall).

    The operating handle is on the right-hand flange of the front, as on a real one:
    up is ON, down is OFF, and it can only be padlocked in OFF, through the lock tab
    under the handle housing. The tab takes two padlocks, which is what makes the
    "share Rosa's lock" shortcut tempting.
    """
    k = Kit(prefix)
    for y in (mid_y - h / 3, mid_y + h / 3):  # strut channel the box bolts to
        k.block([w + 0.12, 0.041, 0.021], [0, y, -0.0105], GALV)
    front = -(0.021 + depth)
    k.block([w, h, depth], [0, mid_y, front + depth / 2], ENCLOSURE, id=f"{prefix}-box")
    # Door on the left, hinged on its outer edge, held by two quarter-turn latches.
    door_w, door_x = w - 0.11, -0.045
    k.block([door_w, h - 0.04, 0.012], [door_x, mid_y, front - 0.006], ENCLOSURE)
    for y in (mid_y - h / 3, mid_y, mid_y + h / 3):
        k.cyl(0.016, 0.06, [door_x - door_w / 2 - 0.004, y, front - 0.008], FRAME)
    for y in (mid_y - h / 4, mid_y + h / 4 - 0.06):
        k.cyl(0.028, 0.012, [door_x + door_w / 2 - 0.03, y, front - 0.018], FRAME, "z")
    k.decal(f"{prefix}-label", label, [door_x, mid_y + h / 2 - 0.085, front - 0.015], [0.26, 0.073])
    k.cyl(0.055, 0.03, [0, mid_y + h / 2 + 0.015, front + depth / 2], GALV)  # conduit hubs
    k.cyl(0.045, 0.03, [0, mid_y - h / 2 - 0.015, front + depth / 2], GALV)

    # Handle housing on the flange, and the lever on its hinge.
    hx, hy = w / 2 - 0.05, mid_y + 0.03
    k.block([0.07, 0.26, 0.02], [hx, hy, front - 0.01], BLACK)
    for y, colour in ((hy + 0.1, GREEN), (hy - 0.1, RED)):  # ON / OFF position marks
        k.block([0.03, 0.022, 0.003], [hx, y, front - 0.021], colour)
    hinge = [hx, hy, front - 0.035]
    lever = k.pivot(f"{prefix}-handle", hinge, start=(HANDLE_ON, 0, 0))
    lever.cyl(0.05, 0.042, hinge, FRAME, "x")
    lever.block([0.024, 0.014, 0.12], [hx, hy, hinge[2] - 0.07], RED)  # rest pose: straight out
    lever.cyl(0.032, 0.055, [hx, hy, hinge[2] - 0.15], BLACK, "z")  # grip

    # Lock tab: a steel tongue below the housing with two padlock holes.
    tab_y = hy - 0.13 - 0.0225
    k.block([0.09, 0.045, 0.004], [hx, tab_y, front - 0.012], STAINLESS)
    holes = [[hx - 0.022, tab_y - 0.008, front - 0.016], [hx + 0.022, tab_y - 0.008, front - 0.016]]
    for hole in holes:
        k.cyl(0.011, 0.003, hole, BLACK, "z")
    # The locks hang clear of the lever's grip, which comes down in front of the tab.
    lock_and_tag(k, prefix, holes[0], "loto-lock-red", "loto-tag-yours", side=-1.0, z=front - 0.024)
    if prefix == "disc":  # only the main disconnect is ever offered a second, borrowed lock
        lock_and_tag(k, f"{prefix}", holes[1], "loto-lock-blue", "loto-tag-rosa", side=1.0, z=front - 0.024)
        for part in k.parts[-2:]:
            part["id"] = part["id"] + "-rosa"
    return k


DISC_AT, HPUD_AT, MP_AT = [-4.6, 0, 4.5], [3.0, 0, 4.5], [-6.0, 0, 1.0]
MP_SIZE = (0.45, 0.70)

# ------------------------------------------------------------ hydraulic power unit

HPU_X, HPU_Z = 3.4, 2.9
HPU_LID = 0.535  # top of the reservoir lid, where the pump set is bolted
HPU_MOTOR_BOX = [HPU_X + 0.15, HPU_LID + 0.31, HPU_Z]
HPU_PORT = [HPU_X - 0.32, HPU_LID + 0.05, HPU_Z - 0.19]  # pressure port on the manifold's front


def hydraulic_power_unit() -> Kit:
    """HPU-3: a 0.9 x 0.6 m reservoir with the motor-pump set on its lid."""
    k = Kit("hpu")
    x, z = HPU_X, HPU_Z
    for dz in (-0.24, 0.24):  # skid runners keep the tank off the floor
        k.box([0.9, 0.1, 0.06], [x, 0, z + dz], FRAME)
    k.box([0.86, 0.42, 0.56], [x, 0.1, z], HYD_BLUE, id="hpu-tank")
    k.box([0.9, 0.015, 0.6], [x, 0.52, z], FRAME)
    # Oil-level sight glass and the drain plug on the front.
    k.block([0.05, 0.22, 0.012], [x - 0.3, 0.33, z - 0.286], BLACK)
    k.block([0.022, 0.17, 0.004], [x - 0.3, 0.33, z - 0.293], AMBER)
    k.cyl(0.035, 0.02, [x + 0.32, 0.15, z - 0.29], GALV, "z")
    k.block([0.2, 0.09, 0.003], [x + 0.05, 0.38, z - 0.282], STAINLESS)  # rating plate
    # Electric motor, bell housing and gear pump in line along the tank.
    my = HPU_LID + 0.15
    k.box([0.24, 0.03, 0.22], [x + 0.15, HPU_LID, z], FRAME)
    k.cyl(0.24, 0.34, [x + 0.15, my, z], MOTOR, "x", id="hpu-motor")
    k.cyl(0.246, 0.07, [x + 0.355, my, z], BLACK, "x")  # fan cowl
    k.block([0.11, 0.07, 0.11], HPU_MOTOR_BOX, MOTOR)
    k.cyl(0.2, 0.1, [x - 0.07, my, z], FRAME, "x")
    k.block([0.12, 0.13, 0.13], [x - 0.18, my, z], GALV)
    # Valve manifold with its solenoid valve, at the front left corner of the lid.
    mx, mz = x - 0.32, z - 0.12
    k.box([0.14, 0.1, 0.14], [mx, HPU_LID, mz], ALUMINIUM)
    k.box([0.05, 0.045, 0.13], [mx, HPU_LID + 0.1, mz], FRAME)
    k.block([0.045, 0.04, 0.05], [mx, HPU_LID + 0.122, mz + 0.085], BLACK)  # solenoid coil
    k.tube([x - 0.2, my - 0.04, z - 0.04], [mx + 0.05, HPU_LID + 0.07, mz + 0.03], 0.022, GALV)  # pump to manifold
    # Return filter and the filler-breather.
    k.cyl(0.1, 0.16, [x - 0.3, HPU_LID + 0.08, z + 0.17], MACHINE)
    k.block([0.11, 0.035, 0.11], [x - 0.3, HPU_LID + 0.177, z + 0.17], GALV)
    k.cyl(0.07, 0.07, [x + 0.36, HPU_LID + 0.035, z + 0.2], YELLOW)
    return k


# ------------------------------------------------------------------------ air drop

COLUMN_X, COLUMN_Z = 4.4, 0.2
PIPE_Z = 0.05  # air pipe centre line, 45 mm proud of the mounting plate
DROP_X, RISER_X = 4.2, 4.56
HEADER_Y, FEED_Y, FRL_Y, VALVE_Y = 3.6, 3.3, 1.34, 1.62
AIR_PIPE = 0.027  # 3/4 inch pipe


def air_drop() -> Kit:
    """Plant air comes along the overhead header, down the drop, through the lockable
    ball valve, the filter-regulator-lubricator and back up to the packer's feed."""
    k = Kit("air")
    # W8 building column, floor to roof, with its base plate.
    for z in (COLUMN_Z - 0.093, COLUMN_Z + 0.093):
        k.box([0.2, 5.0, 0.014], [COLUMN_X, 0, z], STRUCTURAL)
    k.box([0.012, 5.0, 0.172], [COLUMN_X, 0, COLUMN_Z], STRUCTURAL)
    k.box([0.32, 0.02, 0.32], [COLUMN_X, 0, COLUMN_Z], STRUCTURAL)
    for dx in (-0.12, 0.12):
        for dz in (-0.12, 0.12):
            k.cyl(0.03, 0.02, [COLUMN_X + dx, 0.03, COLUMN_Z + dz], GALV)
    # Painted mounting plate on the column's face carries the whole drop.
    plate_z = COLUMN_Z - 0.1 - 0.003
    k.block([0.58, 0.8, 0.006], [4.36, 1.47, plate_z], MACHINE)
    for px in (4.1, 4.62):
        for py in (1.1, 1.84):
            k.cyl(0.018, 0.008, [px, py, plate_z - 0.006], GALV, "z")

    # Header from the compressor side of the plant, and the drop.
    k.run([[5.99, HEADER_Y, PIPE_Z], [DROP_X, HEADER_Y, PIPE_Z], [DROP_X, VALVE_Y + 0.045, PIPE_Z]], AIR_PIPE, AIR_BLUE)
    k.cyl(0.07, 0.02, [5.985, HEADER_Y, PIPE_Z], GALV, "x")  # wall flange
    for hx in (5.5, 4.75):  # clevis hangers from the roof steel
        k.tube([hx, HEADER_Y, PIPE_Z], [hx, 5.0, PIPE_Z], 0.008, GALV)
        k.cyl(0.04, 0.025, [hx, HEADER_Y, PIPE_Z], GALV, "x")
    for y in (2.6, 1.8):  # standoff clamps to the column and plate
        k.block([0.05, 0.03, 0.05], [DROP_X, y, PIPE_Z + 0.02], GALV)

    # Lockable quarter-turn ball valve.
    k.block([0.05, 0.065, 0.05], [DROP_X, VALVE_Y, PIPE_Z], BRASS, id="air-body")
    for dy in (-0.045, 0.045):
        k.cyl(0.04, 0.025, [DROP_X, VALVE_Y + dy, PIPE_Z], BRASS)
    stem_z = PIPE_Z - 0.036
    k.cyl(0.018, 0.022, [DROP_X, VALVE_Y, stem_z + 0.004], GALV, "z")
    # Its lock plate: the lever's hole lines up with this one only when the valve is shut.
    k.block([0.075, 0.024, 0.003], [DROP_X - 0.05, VALVE_Y - 0.012, stem_z + 0.012], STAINLESS)
    k.cyl(0.011, 0.004, [DROP_X - 0.07, VALVE_Y - 0.012, stem_z + 0.011], BLACK, "z")
    lever = k.pivot("air-handle", [DROP_X, VALVE_Y, stem_z], start=STATES["air-handle"]["open"])
    lever.block([0.022, 0.085, 0.005], [DROP_X, VALVE_Y + 0.03, stem_z], STAINLESS)  # rest pose: along the pipe
    lever.block([0.03, 0.09, 0.012], [DROP_X, VALVE_Y + 0.105, stem_z], YELLOW)  # dipped grip
    lever.cyl(0.02, 0.008, [DROP_X, VALVE_Y, stem_z - 0.004], GALV, "z")
    # Closed, the lever lies to the left of the drop: the lock goes through it there.
    hole = [DROP_X - 0.07, VALVE_Y + 0.004, 0]
    lock_and_tag(k, "air", hole, "loto-lock-red", "loto-tag-yours", side=-1.0, z=stem_z - 0.012)
    k.decal("air-tag-only", "loto-tag-yours", [hole[0], VALVE_Y - 0.058, stem_z - 0.014], [0.075, 0.14], cutout=True)

    # Filter, regulator, lubricator, left to right in the direction of flow.
    k.run([[DROP_X, VALVE_Y - 0.045, PIPE_Z], [DROP_X, FRL_Y, PIPE_Z], [RISER_X, FRL_Y, PIPE_Z]], AIR_PIPE, AIR_BLUE)
    fx, rx, lx = 4.29, 4.38, 4.47
    for x, id in ((fx, None), (rx, "air-frl"), (lx, None)):
        k.block([0.07, 0.06, 0.07], [x, FRL_Y, PIPE_Z], FRAME, id=id)
    k.cyl(0.055, 0.11, [fx, FRL_Y - 0.085, PIPE_Z], BOWL)  # filter bowl
    k.cyl(0.03, 0.02, [fx, FRL_Y - 0.15, PIPE_Z], BLACK)  # its drain
    k.cyl(0.05, 0.07, [rx, FRL_Y + 0.065, PIPE_Z], BLACK)  # regulator knob
    k.cyl(0.05, 0.04, [rx, FRL_Y - 0.05, PIPE_Z], FRAME)
    k.cyl(0.055, 0.11, [lx, FRL_Y - 0.085, PIPE_Z], paint(0.80, 0.62, 0.25, 0.8))  # oil in the lubricator
    k.cyl(0.028, 0.03, [lx, FRL_Y + 0.045, PIPE_Z], BOWL)  # drip sight dome
    gauge(k, "air", "loto-gauge-air", [rx, FRL_Y, PIPE_Z - 0.075], 0.12, STATES["air-needle"]["line"][2])

    # Downstream tee: up to the machine, down to the bleed valve and its silencer.
    k.block([0.04, 0.04, 0.04], [RISER_X, FRL_Y, PIPE_Z], BRASS)
    k.tube([RISER_X, FRL_Y, PIPE_Z], [RISER_X, FRL_Y - 0.14, PIPE_Z], 0.02, BRASS)
    bleed_y = FRL_Y - 0.085
    k.block([0.036, 0.04, 0.036], [RISER_X, bleed_y, PIPE_Z], BRASS)
    k.cyl(0.026, 0.05, [RISER_X, FRL_Y - 0.16, PIPE_Z], BRASS)  # sintered silencer
    bleed_z = PIPE_Z - 0.024
    bleed = k.pivot("air-bleed", [RISER_X, bleed_y, bleed_z], start=STATES["air-bleed"]["closed"])
    bleed.block([0.06, 0.016, 0.005], [RISER_X + 0.02, bleed_y, bleed_z], RED)  # rest pose: across the stub
    bleed.cyl(0.014, 0.01, [RISER_X, bleed_y, bleed_z], GALV, "z")

    k.decal("air-label", "loto-label-air", [4.385, VALVE_Y + 0.02, plate_z - 0.006], [0.26, 0.073])
    return k


# -------------------------------------------------------------------- energy paths

TRAY_Y, TRAY_WALL_Z = 3.3, 4.3  # cable tray: along the far wall, then out over the packer


def cable_tray(k: Kit, a, b, width: float = 0.3) -> None:
    """Ladder tray from a to b (level, along x or along z), with the cables lying in it."""
    along_x = abs(b[0] - a[0]) > abs(b[2] - a[2])
    length = abs(b[0] - a[0]) if along_x else abs(b[2] - a[2])
    mid = [(a[i] + b[i]) / 2 for i in range(3)]
    across = lambda off: [mid[0], mid[1], mid[2] + off] if along_x else [mid[0] + off, mid[1], mid[2]]
    for side in (-width / 2, width / 2):
        c = across(side)
        k.block([length, 0.08, 0.012] if along_x else [0.012, 0.08, length], [c[0], c[1] + 0.04, c[2]], GALV)
    rungs = int(length / 0.4)
    for i in range(rungs + 1):
        t = -length / 2 + 0.05 + i * (length - 0.1) / rungs
        at = [mid[0] + t, mid[1] + 0.01, mid[2]] if along_x else [mid[0], mid[1] + 0.01, mid[2] + t]
        k.block([0.03, 0.02, width] if along_x else [width, 0.02, 0.03], at, GALV)
    for off, d, mat in ((-0.06, 0.04, BLACK), (0.03, 0.028, CABLE_ORANGE), (0.085, 0.022, BLACK)):
        c = across(off)
        k.cyl(d, length, [c[0], c[1] + 0.02 + d / 2, c[2]], mat, "x" if along_x else "z")


def energy_paths() -> Kit:
    """Everything that links a source to its load, so each energy can be followed by eye."""
    k = Kit("path")
    conduit = 0.045  # 1-1/4 inch EMT for the feeders
    box_front = lambda depth=0.2: 0.021 + depth / 2  # conduit centre line off the wall

    # Electrical, main: disconnect -> conduit up the wall -> tray -> drop into the cabinet.
    dx, dz = DISC_AT[0], DISC_AT[2] - box_front()
    k.tube([dx, 1.73, dz], [dx, TRAY_Y + 0.02, dz], conduit, GALV)
    for y in (2.2, 2.9):
        strap(k, [dx, y, dz], conduit, "y")
    cable_tray(k, [dx - 0.25, TRAY_Y, TRAY_WALL_Z], [CABINET_X + 0.15, TRAY_Y, TRAY_WALL_Z])
    cable_tray(k, [CABINET_X, TRAY_Y, TRAY_WALL_Z - 0.15], [CABINET_X, TRAY_Y, CP_Z1])
    for x in (-4.4, -3.3, -2.2):  # wall brackets under the tray
        k.block([0.04, 0.04, 0.36], [x, TRAY_Y - 0.02, TRAY_WALL_Z + 0.02], GALV)
    for z in (3.6, 2.7, 1.95):  # trapeze hangers over the bay
        k.block([0.42, 0.04, 0.04], [CABINET_X, TRAY_Y - 0.02, z], GALV)
        for side in (-0.19, 0.19):
            k.tube([CABINET_X + side, TRAY_Y - 0.02, z], [CABINET_X + side, 5.0, z], 0.01, GALV)
    k.tube([CABINET_X, TRAY_Y + 0.02, CP_Z1 + 0.1], [CABINET_X, 1.85, CP_Z1 + 0.1], conduit, GALV)
    k.cyl(0.06, 0.03, [CABINET_X, 1.865, CP_Z1 + 0.1], GALV)

    # Electrical, hydraulics: HPU disconnect -> down the wall -> across to the pump motor.
    hx, hz = HPUD_AT[0], HPUD_AT[2] - box_front()
    bx, by, bz = HPU_MOTOR_BOX
    back = HPU_Z + 0.33  # just behind the tank
    k.run([[hx, 1.07, hz], [hx, 0.03, hz], [bx, 0.03, hz], [bx, 0.03, back], [bx, by, back], [bx, by, bz + 0.055]], 0.035, GALV)
    strap(k, [hx, 0.6, hz], 0.035, "y")
    k.tube([hx, 1.73, hz], [hx, 5.0, hz], conduit, GALV)  # its supply comes down from the roof

    # Electrical, the unlisted one: MP-2 -> down the left wall -> along the floor to the
    # infeed motor. Nothing on the packer's procedure mentions this run.
    mp_w, mp_h = MP_SIZE
    mx, mz = MP_AT[0] + box_front(), MP_AT[2]
    tx, ty, tz = MOTOR_BOX
    k.run([[mx, 1.4 - mp_h / 2 - 0.03, mz], [mx, 0.03, mz], [mx, 0.03, tz], [tx, 0.03, tz], [tx, ty - 0.04, tz]], 0.035, GALV)
    for at, axis in (([mx, 0.6, mz], "y"), ([-5.0, 0.03, tz], "x"), ([-4.2, 0.03, tz], "x")):
        strap(k, at, 0.035, axis)
    k.tube([mx, 1.4 + mp_h / 2 + 0.03, mz], [mx, 5.0, mz], conduit, GALV)  # fed from the mezzanine above
    # What the "unlisted feed" site condition lights up: a sleeve on the wall drop and
    # an arrow strip on the floor beside the run, on the side the learner sees it from.
    k.block([0.06, 0.9, 0.06], [mx, 0.56, mz], paint(1.0, 0.5, 0.08, 0.3), id="mp-glow", glow=GLOW_ORANGE)
    # The art's arrows run toward +x at facing 0 in Unity; turned 180 they lead from the
    # motor back to MP-2, the way you trace a feed to its source.
    k.decal("mp-trace", "loto-trace", [(mx + tx) / 2, 0.006, tz - 0.13], [tx - mx - 0.1, 0.13], facing=180, cutout=True, floor=True)

    # Air: the regulated side goes back up the column and overhead to the packer's corner
    # post, then round the top rail to the valve bank.
    corner = [CP_X - 0.03, CP_Z0 + 0.03]
    k.run(
        [[RISER_X, FRL_Y, PIPE_Z], [RISER_X, FEED_Y, PIPE_Z], [corner[0], FEED_Y, PIPE_Z],
         [corner[0], FEED_Y, corner[1]], [corner[0], GUARD_TOP + 0.075, corner[1] + 0.05]],
        AIR_PIPE, AIR_BLUE,
    )
    for y in (2.0, 2.9):
        k.block([0.08, 0.03, 0.05], [RISER_X - 0.03, y, PIPE_Z + 0.03], GALV)
    for x in (3.6, 2.4):
        k.tube([x, FEED_Y, PIPE_Z], [x, 5.0, PIPE_Z], 0.008, GALV)
        k.cyl(0.04, 0.025, [x, FEED_Y, PIPE_Z], GALV, "x")
    rail_y = GUARD_TOP + 0.075
    k.run([[corner[0], rail_y, corner[1] + 0.05], [corner[0], rail_y, CP_Z1 - 0.03], [0.55, rail_y, CP_Z1 - 0.03], [0.55, 1.945, 1.71]], 0.016, AIR_BLUE, joint="knuckle")

    # Hydraulic: pump manifold -> accumulator safety block -> foot of the lift cylinder.
    hose = 0.028
    px, py, pz = HPU_PORT
    k.cyl(0.036, 0.03, [px, py, pz - 0.015], GALV, "z")
    k.run([[px, py, pz - 0.02], [px, py, pz - 0.14], [px + 0.02, 0.03, pz - 0.3], [ACC_X + 0.17, 0.03, ACC_Z + 0.2],
           [ACC_X + 0.17, 0.05, ACC_Z], [ACC_X + 0.06, ACC_BLOCK_Y, ACC_Z]], hose, BLACK, joint="knuckle")
    k.cyl(0.036, 0.03, [ACC_X + 0.07, ACC_BLOCK_Y, ACC_Z], GALV, "x")
    cx, cy, cz = CYL_PORT
    k.cyl(0.036, 0.03, [ACC_X - 0.07, ACC_BLOCK_Y, ACC_Z], GALV, "x")
    k.run([[ACC_X - 0.06, ACC_BLOCK_Y, ACC_Z], [ACC_X - 0.2, 0.03, ACC_Z - 0.02], [EL_X + 0.2, 0.03, MAST_Z + 0.13],
           [cx + 0.02, 0.05, cz + 0.06], [cx, cy, cz]], hose, BLACK, joint="knuckle")
    return k


# --------------------------------------------------------------------------- build


def build() -> dict:
    """All machine parts for the layout: {"pivots", "boxes", "decals", "props"}."""
    mp = disconnect("mp", "loto-label-mezz", *MP_SIZE)
    # The STOP WORK note gets taped to the wall on the side the learner walks up from.
    mp.decal("mp-note", "loto-note-mezz", [-MP_SIZE[0] / 2 - 0.2, 1.5, -0.004], [0.25, 0.17])
    placed = [
        case_packer().world(),
        infeed_conveyor().world(),
        operator_station().world(),
        case_elevator().world(),
        accumulator().world(),
        disconnect("disc", "loto-label-disconnect").world(DISC_AT),
        disconnect("hpud", "loto-label-hpu").world(HPUD_AT),
        mp.world(MP_AT, MP_YAW),
        hydraulic_power_unit().world(),
        air_drop().world(),
        energy_paths().world(),
    ]
    return {kind: [part for kit in placed for part in kit[kind]] for kind in ("pivots", "boxes", "decals", "props")}


if __name__ == "__main__":
    parts = build()
    print({kind: len(items) for kind, items in parts.items()}, "total", sum(len(v) for v in parts.values()))
