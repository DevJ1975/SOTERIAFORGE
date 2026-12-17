#!/usr/bin/env python3
"""Draw the flat art for Lockout Breakout 3D (the case-packer bay).

Run from games/forge-unity:   python3 "Tools~/loto3d/build_art.py"

Why draw instead of generate: AI pictures garble words, and everything here is words
or numbers a learner has to read (the disconnect label, the gauge dials, the danger
tag, the procedure card). Drawing them in code keeps every letter right and lets a
trainer fix wording by editing one line and re-running.

Writes:
  Assets/ForgeGames/Art/Loto3D/*.png          labels, dials, locks, tags, guard mesh
  Assets/ForgeGames/Resources/ForgeArt/loto-icon-*.png   the picture menu icons

The people (Rosa and the two packers) are drawn here only as plain stand-in
silhouettes so the bay builds and previews. Wave 2 replaces them with photo
cut-outs (ElevenLabs stills, background removed) under the same file names.

Needs Pillow (pip install pillow). Fonts: DejaVu or Liberation on Linux, Arial on a Mac.
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent
ART = PROJECT / "Assets" / "ForgeGames" / "Art" / "Loto3D"
ICONS = PROJECT / "Assets" / "ForgeGames" / "Resources" / "ForgeArt"

# A bold sans that exists on both the cloud box and Jay's Mac.
_BOLD = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
]
_REG = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial.ttf",
]


def _first(paths: list[str]) -> str:
    for p in paths:
        if Path(p).exists():
            return p
    raise SystemExit("No usable font found; install DejaVu or Liberation fonts.")


BOLD, REG = _first(_BOLD), _first(_REG)


def F(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(BOLD if bold else REG, size)


# Safety colours (ANSI Z535 hues, close enough for a screen).
RED = (200, 30, 35)
YELLOW = (250, 200, 20)
GREEN = (30, 150, 70)
BLACK = (20, 20, 22)
WHITE = (248, 248, 245)
STEEL = (150, 155, 160)


def centred(d: ImageDraw.ImageDraw, box, text: str, font, fill) -> None:
    x0, y0, x1, y1 = box
    l, t, r, b = d.textbbox((0, 0), text, font=font)
    d.text(((x0 + x1 - (r - l)) / 2 - l, (y0 + y1 - (b - t)) / 2 - t), text, font=font, fill=fill)


def save(img: Image.Image, folder: Path, name: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    img.save(folder / f"{name}.png", optimize=True)
    print("wrote", (folder / f"{name}.png").relative_to(PROJECT))


# ------------------------------------------------------------------ equipment labels


def plate(lines: list[tuple[str, int]], size=(640, 180), bg=BLACK, fg=WHITE, border=YELLOW) -> Image.Image:
    """An engraved-style equipment ID plate: the words a learner matches to the procedure."""
    img = Image.new("RGBA", size, bg + (255,))
    d = ImageDraw.Draw(img)
    d.rectangle([4, 4, size[0] - 5, size[1] - 5], outline=border, width=8)
    total = sum(s for _, s in lines) + 10 * (len(lines) - 1)
    y = (size[1] - total) / 2
    for text, s in lines:
        centred(d, (0, y, size[0], y + s), text, F(s), fg)
        y += s + 10
    return img


def labels() -> None:
    save(plate([("MAIN DISCONNECT", 50), ("CASE PACKER CP-3  ·  480 V", 34)]), ART, "loto-label-disconnect")
    save(plate([("HYDRAULIC UNIT HPU-3", 46), ("DISCONNECT  ·  460 V", 34)]), ART, "loto-label-hpu")
    save(plate([("SUB-PANEL MP-2", 50), ("CP-3 INFEED MOTOR", 34)]), ART, "loto-label-mezz")
    save(plate([("AIR SUPPLY", 50), ("CP-3 PUSHER  ·  90 PSI", 34)], bg=(20, 60, 140)), ART, "loto-label-air")
    save(plate([("CASE ELEVATOR", 44), ("ACCUMULATOR", 34)], size=(520, 160)), ART, "loto-label-acc")


# ------------------------------------------------------------------ gauges


def gauge(name: str, top: int, step: int, unit: str) -> None:
    """A pressure gauge face with no needle (the needle is its own moving piece).

    The dial runs 270 degrees: zero at lower left, full scale at lower right, the same
    sweep the builder turns the needle through (rotZ = 135 - 270 * value / top).
    """
    s = 512
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([4, 4, s - 4, s - 4], fill=(40, 42, 46, 255))
    d.ellipse([22, 22, s - 22, s - 22], fill=WHITE + (255,))
    cx = cy = s / 2
    for v in range(0, top + 1, step // 2):
        f = v / top
        ang = math.radians(225 - 270 * f)  # screen angle: 225 deg = lower left
        major = v % step == 0
        r0, r1 = (s / 2 - 40, s / 2 - 70) if major else (s / 2 - 40, s / 2 - 56)
        d.line(
            [(cx + r0 * math.cos(ang), cy - r0 * math.sin(ang)), (cx + r1 * math.cos(ang), cy - r1 * math.sin(ang))],
            fill=BLACK,
            width=7 if major else 4,
        )
        if major:
            rt = s / 2 - 105
            centred(d, (cx + rt * math.cos(ang) - 50, cy - rt * math.sin(ang) - 22,
                        cx + rt * math.cos(ang) + 50, cy - rt * math.sin(ang) + 22), str(v), F(34), BLACK)
    # A green band at zero: the reading the learner is working toward.
    d.arc([40, 40, s - 40, s - 40], start=135, end=135 + 12, fill=GREEN, width=14)
    centred(d, (0, cy + 70, s, cy + 120), unit, F(40), BLACK)
    d.ellipse([cx - 22, cy - 22, cx + 22, cy + 22], fill=BLACK)
    save(img, ART, name)


def needle() -> None:
    img = Image.new("RGBA", (32, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(16, 0), (26, 250), (6, 250)], fill=RED + (255,))
    save(img, ART, "loto-needle")


# ------------------------------------------------------------------ locks and tags


def padlock(name: str, body) -> None:
    """A personal safety padlock: coloured body, steel shackle, a name label slot."""
    img = Image.new("RGBA", (256, 400), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([70, 10, 186, 200], radius=58, outline=(190, 195, 200, 255), width=22)
    d.rounded_rectangle([20, 150, 236, 390], radius=26, fill=body + (255,))
    d.rounded_rectangle([50, 230, 206, 300], radius=8, fill=WHITE + (255,))
    centred(d, (50, 230, 206, 300), "LOCKED", F(30), BLACK)
    d.ellipse([110, 320, 146, 356], fill=(30, 30, 30, 255))
    save(img, ART, name)


def danger_tag(name: str, who: str) -> None:
    """DANGER / DO NOT OPERATE tag with who applied it (1910.147(c)(5)(ii)(C) and (d)(4))."""
    w, h = 300, 560
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=24, fill=WHITE + (255,), outline=BLACK, width=4)
    d.ellipse([w / 2 - 22, 22, w / 2 + 22, 66], fill=(0, 0, 0, 0), outline=STEEL, width=8)
    d.rectangle([14, 90, w - 14, 190], fill=RED)
    d.ellipse([28, 108, 92, 172], fill=WHITE)
    d.text((48, 108), "!", font=F(58), fill=RED)
    centred(d, (90, 90, w - 14, 190), "DANGER", F(52), WHITE)
    centred(d, (14, 210, w - 14, 270), "DO NOT", F(46), BLACK)
    centred(d, (14, 270, w - 14, 330), "OPERATE", F(46), BLACK)
    d.line([(30, 360), (w - 30, 360)], fill=BLACK, width=2)
    centred(d, (14, 370, w - 14, 410), "LOCKED OUT BY", F(26, False), BLACK)
    centred(d, (14, 410, w - 14, 470), who, F(40), BLACK)
    centred(d, (14, 480, w - 14, 520), "CP-3 JAM", F(26, False), BLACK)
    save(img, ART, name)


# ------------------------------------------------------------------ the machine


def guard_mesh(name: str, label: str | None) -> None:
    """Welded wire guard panel in safety yellow, holes cut out so the jam shows through."""
    w, h = 700, 550
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    frame = YELLOW + (255,)
    d.rectangle([0, 0, w - 1, h - 1], outline=frame, width=26)
    wire = (60, 62, 60, 255)
    for x in range(26, w - 26, 26):
        d.line([(x, 26), (x, h - 26)], fill=wire, width=3)
    for y in range(26, h - 26, 26):
        d.line([(26, y), (w - 26, y)], fill=wire, width=3)
    if label:
        d.rectangle([w / 2 - 190, h - 120, w / 2 + 190, h - 44], fill=YELLOW + (255,))
        centred(d, (w / 2 - 190, h - 120, w / 2 + 190, h - 44), label, F(30), BLACK)
    save(img, ART, name)


def belt() -> None:
    img = Image.new("RGBA", (1024, 200), (38, 40, 42, 255))
    d = ImageDraw.Draw(img)
    for x in range(0, 1024, 40):
        d.line([(x, 0), (x, 200)], fill=(55, 57, 60, 255), width=4)
    d.rectangle([0, 0, 1023, 10], fill=(120, 124, 128, 255))
    d.rectangle([0, 190, 1023, 199], fill=(120, 124, 128, 255))
    save(img, ART, "loto-belt")


def panel_face() -> None:
    """Operator station face: STOP, START, the run lamp and a selector. The lamp is a separate decal."""
    w, h = 380, 300
    img = Image.new("RGBA", (w, h), (70, 74, 80, 255))
    d = ImageDraw.Draw(img)
    centred(d, (0, 8, w, 50), "CASE PACKER CP-3", F(26), WHITE)
    d.ellipse([40, 90, 160, 210], fill=(120, 10, 12, 255))
    d.ellipse([52, 102, 148, 198], fill=RED + (255,))
    centred(d, (30, 222, 170, 262), "STOP", F(30), WHITE)
    d.ellipse([230, 110, 320, 200], fill=GREEN + (255,))
    centred(d, (200, 222, 350, 262), "START", F(30), WHITE)
    d.ellipse([255, 56, 295, 96], fill=(20, 50, 25, 255))
    centred(d, (190, 56, 250, 96), "RUN", F(20), WHITE)
    save(img, ART, "loto-panel-face")
    lamp = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    ImageDraw.Draw(lamp).ellipse([2, 2, 62, 62], fill=(90, 255, 120, 255))
    save(lamp.filter(ImageFilter.GaussianBlur(1)), ART, "loto-lamp-run")


def procedure_card() -> None:
    """The machine's posted energy control procedure, short form, as plants post them.

    It lists the three sources the written procedure knows about. On some runs the
    learner finds a fourth (the MP-2 feed): the card is the thing that's wrong then.
    """
    w, h = 600, 800
    img = Image.new("RGBA", (w, h), WHITE + (255,))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w - 1, 110], fill=RED)
    centred(d, (0, 0, w, 60), "ENERGY CONTROL", F(44), WHITE)
    centred(d, (0, 55, w, 105), "PROCEDURE  ·  CP-3 CASE PACKER", F(28), WHITE)
    rows = [
        ("⚡", "ELECTRIC 480 V", "Main disconnect, CP-3", "Lock OFF"),
        ("≋", "AIR 90 PSI", "Ball valve, pusher drop", "Lock closed, bleed to 0"),
        ("◉", "HYDRAULIC", "HPU-3 disconnect", "Lock OFF"),
        ("↓", "GRAVITY", "Case elevator, raised", "Lower or pin"),
    ]
    y = 140
    for icon, a, b, c in rows:
        d.rounded_rectangle([24, y, w - 24, y + 130], radius=12, outline=BLACK, width=3)
        d.ellipse([40, y + 25, 120, y + 105], fill=YELLOW)
        centred(d, (40, y + 25, 120, y + 105), icon, F(46), BLACK)
        d.text((140, y + 14), a, font=F(32), fill=BLACK)
        d.text((140, y + 56), b, font=F(26, False), fill=BLACK)
        d.text((140, y + 90), c, font=F(24), fill=RED)
        y += 146
    centred(d, (0, h - 70, w, h - 20), "Verify zero energy before work", F(28), BLACK)
    save(img, ART, "loto-procedure-card")


def station() -> None:
    """The lockout station board: hooks with red personal locks, tags and hasps."""
    w, h = 900, 700
    img = Image.new("RGBA", (w, h), (235, 235, 230, 255))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w - 1, 120], fill=RED)
    centred(d, (0, 0, w, 120), "LOCKOUT STATION", F(64), WHITE)
    for i in range(6):
        x = 70 + i * 135
        d.line([(x + 30, 160), (x + 30, 190)], fill=STEEL, width=8)
        d.rounded_rectangle([x + 8, 220, x + 52, 260], radius=18, outline=STEEL, width=8)
        d.rounded_rectangle([x, 240, x + 60, 320], radius=8, fill=RED)
    for i in range(5):
        x = 90 + i * 160
        d.rounded_rectangle([x, 380, x + 90, 560], radius=10, fill=WHITE, outline=BLACK, width=3)
        d.rectangle([x + 6, 400, x + 84, 440], fill=RED)
        centred(d, (x + 6, 400, x + 84, 440), "DANGER", F(16), WHITE)
    centred(d, (0, 600, w, 680), "Your lock. Your key. Your life.", F(40), BLACK)
    save(img, ART, "loto-station")


def note() -> None:
    w, h = 500, 340
    img = Image.new("RGBA", (w, h), YELLOW + (255,))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w - 1, h - 1], outline=BLACK, width=6)
    centred(d, (0, 20, w, 90), "STOP WORK", F(56), BLACK)
    centred(d, (0, 110, w, 160), "Procedure is missing", F(34, False), BLACK)
    centred(d, (0, 160, w, 210), "the MP-2 infeed feed.", F(34, False), BLACK)
    centred(d, (0, 240, w, 300), "Safety: fix it first.", F(34), BLACK)
    save(img, ART, "loto-note-mezz")


def trace() -> None:
    """The glowing line the learner follows from the infeed motor to MP-2 (unlisted feed runs)."""
    img = Image.new("RGBA", (1024, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 14, 1023, 50], radius=18, fill=(255, 150, 20, 230))
    for x in range(30, 1000, 90):
        d.polygon([(x, 20), (x + 40, 32), (x, 44)], fill=(255, 245, 200, 255))
    save(img.filter(ImageFilter.GaussianBlur(1.5)), ART, "loto-trace")


def floor_line() -> None:
    img = Image.new("RGBA", (1024, 32), YELLOW + (235,))
    save(img, ART, "loto-floor-line")


# ------------------------------------------------------------------ stand-in people


def person(name: str, shirt, pose: str) -> None:
    """A plain stand-in figure (wave 2 replaces it with a photo cut-out, same file name).

    pose: "work" faces the line, "clear" steps back with a hand up (I heard you).
    """
    w, h = 400, 1000
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    skin = (150, 110, 85, 255)
    d.ellipse([150, 40, 250, 150], fill=skin)
    d.chord([140, 20, 260, 120], start=180, end=360, fill=(240, 200, 30, 255))  # hard hat
    d.rounded_rectangle([110, 160, 290, 520], radius=40, fill=shirt + (255,))
    d.rectangle([120, 260, 280, 290], fill=(220, 230, 60, 255))  # hi-vis stripe
    d.rounded_rectangle([125, 510, 195, 960], radius=20, fill=(40, 50, 70, 255))
    d.rounded_rectangle([205, 510, 275, 960], radius=20, fill=(40, 50, 70, 255))
    if pose == "clear":
        d.rounded_rectangle([280, 60, 330, 260], radius=22, fill=shirt + (255,))
        d.ellipse([275, 20, 335, 80], fill=skin)
        d.rounded_rectangle([70, 170, 120, 440], radius=22, fill=shirt + (255,))
    else:
        d.rounded_rectangle([70, 170, 120, 440], radius=22, fill=shirt + (255,))
        d.rounded_rectangle([280, 170, 330, 440], radius=22, fill=shirt + (255,))
    save(img, ART, name)


# ------------------------------------------------------------------ picture menu icons


def icon(name: str, draw) -> None:
    """A 256 px round icon for the picture menu: low-literacy players choose by picture."""
    s = 256
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([4, 4, s - 4, s - 4], fill=(32, 36, 40, 255), outline=(240, 240, 235, 255), width=8)
    draw(d, s)
    save(img, ICONS, f"loto-icon-{name}")


def _read(d, s):
    d.rectangle([70, 50, 186, 206], fill=WHITE)
    d.rectangle([70, 50, 186, 84], fill=RED)
    for y in (110, 140, 170):
        d.line([(88, y), (168, y)], fill=BLACK, width=8)


def _talk(d, s):
    d.rounded_rectangle([46, 60, 210, 160], radius=30, fill=WHITE)
    d.polygon([(80, 150), (70, 200), (120, 155)], fill=WHITE)
    for x in (88, 128, 168):
        d.ellipse([x - 10, 100, x + 10, 120], fill=BLACK)


def _stop(d, s):
    pts = [(s / 2 + 80 * math.cos(math.radians(22.5 + 45 * i)), s / 2 + 80 * math.sin(math.radians(22.5 + 45 * i))) for i in range(8)]
    d.polygon(pts, fill=RED)
    centred(d, (0, 0, s, s), "STOP", F(44), WHITE)


def _off(d, s):
    d.rounded_rectangle([88, 50, 168, 206], radius=12, fill=STEEL)
    d.rounded_rectangle([108, 130, 148, 200], radius=10, fill=RED)
    centred(d, (0, 56, s, 110), "OFF", F(34), BLACK)


def _valve(d, s):
    d.rectangle([116, 40, 140, 216], fill=STEEL)
    d.ellipse([96, 104, 160, 152], fill=(200, 200, 205))
    d.rounded_rectangle([60, 118, 196, 138], radius=8, fill=RED)


def _lock(d, s):
    d.rounded_rectangle([90, 40, 166, 140], radius=38, outline=(200, 205, 210), width=16)
    d.rounded_rectangle([70, 110, 186, 214], radius=14, fill=RED)
    d.ellipse([116, 146, 140, 170], fill=BLACK)


def _lower(d, s):
    d.rectangle([70, 70, 186, 92], fill=YELLOW)
    d.rectangle([118, 100, 138, 180], fill=WHITE)
    d.polygon([(90, 170), (166, 170), (128, 214)], fill=WHITE)


def _bleed(d, s):
    d.ellipse([56, 56, 200, 200], fill=WHITE)
    d.line([(128, 128), (84, 172)], fill=RED, width=10)
    centred(d, (90, 92, 166, 140), "0", F(40), GREEN)


def _try(d, s):
    d.ellipse([70, 70, 186, 186], fill=GREEN)
    d.ellipse([88, 88, 168, 168], fill=(60, 190, 100))
    d.line([(60, 60), (196, 196)], fill=WHITE, width=10)  # pressed, nothing happens


def _reach(d, s):
    d.rounded_rectangle([60, 110, 200, 150], radius=20, fill=(215, 170, 140))
    for i, x in enumerate((150, 165, 180, 195)):
        d.rounded_rectangle([x, 90 + i * 4, x + 14, 130], radius=6, fill=(215, 170, 140))
    for x in range(40, 220, 26):
        d.line([(x, 60), (x, 196)], fill=YELLOW, width=4)


def _door(d, s):
    d.rectangle([60, 50, 196, 206], outline=YELLOW, width=10)
    d.polygon([(130, 50), (190, 70), (190, 190), (130, 206)], fill=(90, 90, 60))
    d.rectangle([66, 120, 86, 150], fill=RED)


def _under(d, s):
    d.rectangle([50, 60, 206, 84], fill=YELLOW)
    d.rounded_rectangle([90, 140, 200, 170], radius=14, fill=(215, 170, 140))
    d.polygon([(110, 96), (146, 96), (128, 124)], fill=RED)


def _share(d, s):
    d.rounded_rectangle([60, 70, 126, 170], radius=14, fill=(40, 90, 200))
    d.rounded_rectangle([136, 70, 202, 170], radius=14, outline=RED, width=10)
    d.line([(136, 70), (202, 170)], fill=RED, width=10)


def _tag(d, s):
    d.rounded_rectangle([86, 50, 170, 210], radius=12, fill=WHITE)
    d.rectangle([92, 80, 164, 116], fill=RED)
    d.ellipse([116, 56, 140, 72], outline=STEEL, width=4)


def _skip(d, s):
    d.polygon([(60, 70), (130, 128), (60, 186)], fill=WHITE)
    d.polygon([(126, 70), (196, 128), (126, 186)], fill=WHITE)


def _trace(d, s):
    d.line([(50, 190), (110, 130), (150, 150), (206, 70)], fill=(255, 150, 20), width=14)
    d.rectangle([186, 50, 226, 90], fill=STEEL)


def _sign(d, s):
    d.rectangle([70, 50, 186, 206], fill=WHITE)
    d.line([(90, 130), (120, 160), (170, 96)], fill=GREEN, width=14)


ICON_SET = {
    "read": _read, "talk": _talk, "stop": _stop, "off": _off, "valve": _valve,
    "lock": _lock, "lower": _lower, "bleed": _bleed, "try": _try, "reach": _reach,
    "door": _door, "under": _under, "share": _share, "tag": _tag, "skip": _skip,
    "trace": _trace, "sign": _sign,
}


def main() -> None:
    labels()
    gauge("loto-gauge-air", 160, 20, "PSI")
    gauge("loto-gauge-acc", 3000, 500, "PSI")
    needle()
    padlock("loto-lock-red", RED)
    padlock("loto-lock-blue", (40, 90, 200))
    danger_tag("loto-tag-yours", "YOU")
    danger_tag("loto-tag-rosa", "R. DIAZ")
    guard_mesh("loto-guard-mesh", None)
    guard_mesh("loto-guard-door", "INTERLOCKED DOOR")
    belt()
    panel_face()
    procedure_card()
    station()
    note()
    trace()
    floor_line()
    person("loto-packer-a-work", (40, 110, 160), "work")
    person("loto-packer-a-clear", (40, 110, 160), "clear")
    person("loto-packer-b-work", (150, 60, 50), "work")
    person("loto-packer-b-clear", (150, 60, 50), "clear")
    person("loto-rosa", (60, 130, 90), "work")
    for name, fn in ICON_SET.items():
        icon(name, fn)


if __name__ == "__main__":
    main()
