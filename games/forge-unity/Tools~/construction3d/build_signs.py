#!/usr/bin/env python3
"""Draw the signs, stencils and tags for the construction Site Walk sims.

Run from games/forge-unity (needs Pillow):   python3 "Tools~/construction3d/build_signs.py"

Why code and not AI images: the words on these are the lesson. An image model garbles
"HOLE" and invents tag fields; a drawn tag says exactly what a real one says. After
drawing, a light wear pass (dust, scuffs) so they don't look pasted onto the scanned
concrete. Photos of people and gear (the cut harness, the lanyard on the conduit) are
ElevenLabs cut-outs instead, saved into the same folder.

Writes PNGs to Assets/ForgeGames/Art/Construction3D/ (committed: small, and the scenes
need them). The site name "Level Six Builders" is invented on purpose: no real
contractor's name or phone number goes on training art.
"""

from __future__ import annotations

import random
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

PROJECT = Path(__file__).resolve().parents[2]
OUT = PROJECT / "Assets" / "ForgeGames" / "Art" / "Construction3D"
OUT.mkdir(parents=True, exist_ok=True)

FONTS = Path("/usr/share/fonts/truetype/freefont")
BOLD, REG = FONTS / "FreeSansBold.ttf", FONTS / "FreeSans.ttf"
for mac in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf"):
    if not BOLD.exists() and Path(mac).exists():
        BOLD, REG = Path(mac), Path(mac.replace(" Bold", ""))
if not BOLD.exists():  # Linux containers without freefont
    BOLD = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    REG = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")

SAFETY_RED = (200, 16, 46)  # ANSI Z535 danger red
SAFETY_YELLOW = (255, 205, 0)
SAFETY_GREEN = (0, 132, 61)
INK = (24, 24, 24)


def F(size: int, path: Path = BOLD) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def centered(d: ImageDraw.ImageDraw, box, text, font, fill):
    x0, y0, x1, y1 = box
    w, h = d.textbbox((0, 0), text, font=font)[2:]
    d.text((x0 + (x1 - x0 - w) / 2, y0 + (y1 - y0 - h) / 2 - font.size * 0.1), text, font=font, fill=fill)


def wear(img: Image.Image, seed: int, dust=0.10) -> Image.Image:
    """Dust and a few scuffs: a sign that has been on site for a month."""
    rnd = random.Random(seed)
    w, h = img.size
    grime = Image.new("RGBA", img.size, (0, 0, 0, 0))
    g = ImageDraw.Draw(grime)
    for _ in range(int(w * h / 900)):
        x, y = rnd.randrange(w), rnd.randrange(h)
        r = rnd.choice((1, 1, 2, 3))
        g.ellipse((x - r, y - r, x + r, y + r), fill=(120, 100, 80, int(255 * dust * rnd.random())))
    for _ in range(6):
        x, y = rnd.randrange(w), rnd.randrange(h)
        g.line((x, y, x + rnd.randrange(-40, 40), y + rnd.randrange(-6, 6)), fill=(255, 255, 255, 60), width=2)
    grime = grime.filter(ImageFilter.GaussianBlur(0.8))
    out = img.convert("RGBA")
    out.alpha_composite(grime)
    return out


def save(img: Image.Image, name: str):
    img.save(OUT / f"{name}.png", optimize=True)
    print("wrote", (OUT / f"{name}.png").relative_to(PROJECT))


def stencil_hole():
    """Spray-painted "HOLE" on the good cover (1926.502(i)(4): marked HOLE or COVER).
    Transparent background: it sits on the plywood. Stencil bridges in the letters."""
    w, h = 1024, 512
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = F(330)
    centered(d, (0, 0, w, h), "HOLE", font, (230, 40, 30, 235))
    # Stencil bridges: thin horizontal gaps through every letter.
    for y in (h * 0.38, h * 0.62):
        d.rectangle((0, y - 6, w, y + 6), fill=(0, 0, 0, 0))
    # Overspray: soften the edges like a can held a hand away.
    blur = img.filter(ImageFilter.GaussianBlur(3))
    img = Image.alpha_composite(blur, img)
    save(img, "stencil-hole")


def tag_anchor():
    """The rated anchor's tag: what a real one carries (rating, standard, last check)."""
    w, h = 400, 640
    img = Image.new("RGBA", (w, h), SAFETY_YELLOW + (255,))
    d = ImageDraw.Draw(img)
    d.ellipse((w / 2 - 28, 26, w / 2 + 28, 82), fill=(60, 60, 60, 255))  # the hole it hangs by
    d.ellipse((w / 2 - 18, 36, w / 2 + 18, 72), fill=(0, 0, 0, 0))
    centered(d, (0, 100, w, 170), "ANCHOR", F(64), INK)
    centered(d, (0, 170, w, 230), "POINT", F(64), INK)
    d.rectangle((24, 250, w - 24, 254), fill=INK)
    lines = [("RATED", "5,000 LB"), ("USERS", "1 PERSON"), ("INSTALLED", "QUALIFIED"), ("", "PERSON"), ("INSPECTED", "TODAY")]
    y = 272
    for k, v in lines:
        d.text((28, y), k, font=F(30, REG), fill=INK)
        d.text((w - 28 - d.textlength(v, font=F(30)), y), v, font=F(30), fill=INK)
        y += 56
    d.rectangle((24, h - 74, w - 24, h - 70), fill=INK)
    centered(d, (0, h - 66, w, h - 16), "ANSI Z359", F(30, REG), INK)
    save(wear(img, 7), "tag-anchor")


def sign_level_six():
    """The invented site board on the core wall."""
    w, h = 1200, 800
    img = Image.new("RGBA", (w, h), (245, 245, 240, 255))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, w, 170), fill=(20, 56, 96, 255))
    centered(d, (0, 0, w, 170), "LEVEL SIX BUILDERS", F(92), (255, 255, 255))
    centered(d, (0, 190, w, 290), "HARD HAT AREA", F(84), INK)
    rows = [
        "Fall protection at 6 ft and up",
        "Tie off only to marked anchors",
        "Covers stay put. Ask before you lift one.",
        "See something? Stop and tell your foreman.",
    ]
    y = 320
    for r in rows:
        d.ellipse((80, y + 18, 104, y + 42), fill=SAFETY_RED)
        d.text((130, y), r, font=F(54, REG), fill=INK)
        y += 100
    d.rectangle((0, h - 40, w, h), fill=SAFETY_YELLOW)
    save(wear(img, 11), "sign-level-six")


def sign_l6():
    """Floor number stencilled on the core: crews call floors by these."""
    w = h = 512
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((20, 20, w - 20, h - 20), outline=(30, 30, 30, 230), width=18)
    centered(d, (0, 0, w, h), "L6", F(300), (30, 30, 30, 235))
    save(img, "sign-l6")


def banner():
    """Same Trainovations banner the HazCom rooms use (Jay asked for it on a wall)."""
    src = PROJECT / "Assets" / "ForgeGames" / "Art" / "Hazcom3D" / "banner-trainovations.png"
    if src.exists():
        shutil.copyfile(src, OUT / "banner-trainovations.png")
        print("copied banner-trainovations.png")


def danger_tag():
    """The DANGER tag the hunt hangs on a spot: same art as the HazCom rooms."""
    src = PROJECT / "Assets" / "ForgeGames" / "Art" / "Hazcom3D" / "danger-tag.png"
    if src.exists():
        shutil.copyfile(src, OUT / "danger-tag.png")
        print("copied danger-tag.png")


def mortar_splat():
    """Dried mortar droppings on the planks under a mason's station. Drawn, not
    generated: it only has to say "old and dirty" from standing height, and it must
    not look like damage (it sits on a spot whose answer is "fine")."""
    w, h = 768, 600
    rnd = random.Random(23)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for _ in range(260):
        # Blobs thin out away from the middle, like droppings round a mortar board.
        x = int(rnd.gauss(w / 2, w / 5.5))
        y = int(rnd.gauss(h / 2, h / 5.5))
        r = int(abs(rnd.gauss(0, 9))) + 2
        g = rnd.randrange(150, 185)
        d.ellipse((x - r, y - r * rnd.uniform(0.6, 1), x + r, y + r * rnd.uniform(0.6, 1)), fill=(g, g - 3, g - 9, rnd.randrange(90, 190)))
    img = img.filter(ImageFilter.GaussianBlur(1.6))
    save(img, "mortar-splat")


def tag_scaffold():
    """The scaffold tag at the foot of the ladder. It is blank on purpose: the learner
    is doing this shift's check, so nobody has signed yet. A green SAFE tag would give
    the answer away, and a red one would be a hazard sitting in a "fine" close-up."""
    w, h = 400, 650
    img = Image.new("RGBA", (w, h), (250, 248, 240, 255))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, w, 150), fill=SAFETY_YELLOW)
    d.ellipse((w / 2 - 24, 14, w / 2 + 24, 62), fill=(60, 60, 60, 255))
    d.ellipse((w / 2 - 15, 23, w / 2 + 15, 53), fill=(0, 0, 0, 0))
    centered(d, (0, 66, w, 146), "SCAFFOLD TAG", F(46), INK)
    centered(d, (0, 166, w, 216), "CHECK BEFORE", F(38), INK)
    centered(d, (0, 214, w, 264), "EACH SHIFT", F(38), INK)
    y = 300
    for k in ("DATE", "TIME", "CHECKED BY"):
        d.text((28, y), k, font=F(26, REG), fill=INK)
        d.rectangle((28, y + 62, w - 28, y + 65), fill=INK)
        y += 96
    centered(d, (0, h - 60, w, h - 14), "COMPETENT PERSON", F(26, REG), INK)
    save(wear(img, 19), "tag-scaffold")


# ---------------------------------------------------------------------------- reason icons
#
# Jay's rule (2026-12-16): some learners can't read or write well, so a choice is never
# words alone. Each "what's wrong here?" reason in a hazard hunt gets a pictogram, named
# in the view file as "icon": "reason-<id>" and shown in the 3D hunt's picker with a
# one-to-four word label under it.
#
# Drawn here, not generated, for the same reason as the signs: the picture is the
# answer, so it has to show exactly the fault and nothing else. One visual grammar
# across all of them, so it can be learned once:
#   black  = what is there        red dashes = the part that is missing
#   red zigzag = broken           red arrow  = what falls (a person or a thing)
# Red is never the only cue (colour-blind learners): missing is dashed, broken is a
# zigzag, falling is an arrow.

ICON = 512  # drawn big, saved at 256: cheap anti-aliasing
RED = SAFETY_RED + (255,)
BLACK = INK + (255,)
WOOD = (196, 150, 92, 255)
GREY = (150, 150, 146, 255)


def _tile():
    img = Image.new("RGBA", (ICON, ICON), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((8, 8, ICON - 8, ICON - 8), 56, fill=(250, 248, 240, 255), outline=BLACK, width=12)
    return img, d


def _line(d, pts, fill=BLACK, width=26):
    d.line(pts, fill=fill, width=width, joint="curve")
    for x, y in (pts[0], pts[-1]):  # round caps
        d.ellipse((x - width / 2, y - width / 2, x + width / 2, y + width / 2), fill=fill)


def _dashes(d, a, b, width=20, dash=34, gap=24):
    """A red dashed line: "this part is missing"."""
    (ax, ay), (bx, by) = a, b
    length = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
    t = 0.0
    while t < length:
        e = min(t + dash, length)
        d.line((ax + (bx - ax) * t / length, ay + (by - ay) * t / length,
                ax + (bx - ax) * e / length, ay + (by - ay) * e / length), fill=RED, width=width)
        t += dash + gap


def _arrow_down(d, x, y0, y1, width=24):
    """A red arrow: "this is what falls"."""
    d.line((x, y0, x, y1 - 30), fill=RED, width=width)
    d.polygon([(x - 44, y1 - 46), (x + 44, y1 - 46), (x, y1)], fill=RED)


def _person(d, x, feet, h=190):
    """A plain standing figure, feet at (x, feet)."""
    head = h * 0.17
    d.ellipse((x - head, feet - h, x + head, feet - h + 2 * head), fill=BLACK)
    _line(d, [(x, feet - h + 2 * head + 8), (x, feet - h * 0.42)], width=34)
    _line(d, [(x, feet - h * 0.42), (x - 26, feet)], width=22)
    _line(d, [(x, feet - h * 0.42), (x + 26, feet)], width=22)


def _save_icon(img, name):
    (OUT / "icons").mkdir(exist_ok=True)
    img.resize((256, 256), Image.LANCZOS).save(OUT / "icons" / f"{name}.png", optimize=True)
    print("wrote", (OUT / "icons" / f"{name}.png").relative_to(PROJECT))


def _block(d, cx, cy, w, h, angle):
    """A concrete block seen end on, turned by `angle` degrees."""
    b = Image.new("RGBA", (w + 16, h + 16), (0, 0, 0, 0))
    bd = ImageDraw.Draw(b)
    bd.rectangle((8, 8, w + 8, h + 8), fill=GREY, outline=BLACK, width=10)
    for k in (0.3, 0.7):  # the two hollow cores
        bd.rectangle((8 + w * k - w * 0.12, 8 + h * 0.28, 8 + w * k + w * 0.12, 8 + h * 0.72), fill=(95, 95, 92, 255))
    b = b.rotate(angle, expand=True, resample=Image.BICUBIC)
    d._image.alpha_composite(b, (int(cx - b.width / 2), int(cy - b.height / 2)))


def icons():
    # Scaffold leg sitting on loose block instead of a base plate and mudsill.
    img, d = _tile()
    _line(d, [(256, 60), (256, 268)], width=40)
    _block(d, 250, 318, 210, 84, 9)
    _block(d, 268, 404, 210, 84, -5)
    d.line((60, 452, 452, 452), fill=BLACK, width=12)
    d.line([(388, 250), (420, 290), (392, 318), (428, 356)], fill=RED, width=18)  # it cracks
    d.line([(124, 250), (92, 290), (120, 318), (84, 356)], fill=RED, width=18)
    _save_icon(img, "reason-bad-footing")

    # A person at the end of a platform with no rail.
    img, d = _tile()
    d.rectangle((60, 330, 340, 362), fill=WOOD, outline=BLACK, width=8)
    _line(d, [(110, 362), (110, 452)], width=24)
    _person(d, 230, 328)
    _dashes(d, (340, 328), (340, 150))
    _dashes(d, (340, 150), (236, 150))
    _arrow_down(d, 410, 250, 452)
    _save_icon(img, "reason-no-guardrail")

    # A plank that sticks out too far past its support and tips when stepped on.
    img, d = _tile()
    for x in (110, 286):
        _line(d, [(x, 300), (x, 452)], width=30)
    pts = [(96, 196), (452, 330), (442, 360), (86, 226)]
    d.polygon(pts, fill=WOOD)
    d.line(pts + pts[:1], fill=BLACK, width=8)
    _dashes(d, (300, 262), (360, 262), width=16, dash=22, gap=14)  # how far it should reach
    _arrow_down(d, 420, 370, 470)
    _save_icon(img, "reason-plank-tip")

    # A deck seen end on: planks side by side with one missing.
    img, d = _tile()
    _line(d, [(70, 320), (442, 320)], width=26)  # the frame they sit on
    for i in range(5):
        x = 76 + i * 74
        if i == 2:
            d.rectangle((x + 4, 262, x + 62, 302), outline=RED, width=1)
            _dashes(d, (x + 4, 262), (x + 62, 262), width=12, dash=18, gap=12)
            continue
        d.rectangle((x, 260, x + 66, 304), fill=WOOD, outline=BLACK, width=8)
    _person(d, 258, 252, h=150)
    _arrow_down(d, 258, 330, 456)
    _save_icon(img, "reason-deck-gap")

    # Two legs with only half of their X brace.
    img, d = _tile()
    for x in (120, 392):
        _line(d, [(x, 70), (x, 446)], width=34)
    _line(d, [(120, 150), (392, 366)], width=20)
    _dashes(d, (392, 150), (120, 366), width=20)
    for x, y in ((120, 150), (392, 366), (392, 150), (120, 366)):
        d.ellipse((x - 20, y - 20, x + 20, y + 20), fill=BLACK)
    _save_icon(img, "reason-brace-loose")

    # A bent tube.
    img, d = _tile()
    _line(d, [(214, 64), (214, 190), (306, 262), (214, 334), (214, 448)], width=44)
    for a, b in (((344, 206), (420, 170)), ((356, 262), (440, 262)), ((344, 318), (420, 354))):
        d.line((a, b), fill=RED, width=18)
    _save_icon(img, "reason-damaged-part")

    # A block falling toward a hard hat.
    img, d = _tile()
    d.rectangle((60, 96, 300, 126), fill=WOOD, outline=BLACK, width=8)
    _block(d, 356, 150, 120, 76, -28)
    _arrow_down(d, 356, 214, 318, width=22)
    d.pieslice((246, 316, 466, 536), 180, 360, fill=SAFETY_YELLOW + (255,), outline=BLACK, width=10)
    d.rounded_rectangle((222, 418, 490, 446), 12, fill=SAFETY_YELLOW + (255,), outline=BLACK, width=10)
    _save_icon(img, "reason-falling-objects")

    # A high platform with no ladder to it.
    img, d = _tile()
    d.rectangle((250, 120, 452, 152), fill=WOOD, outline=BLACK, width=8)
    _line(d, [(420, 152), (420, 452)], width=24)
    d.line((60, 452, 452, 452), fill=BLACK, width=12)
    for x in (130, 220):
        _dashes(d, (x, 452), (x, 96), width=18)
    for y in (380, 300, 220, 140):
        _dashes(d, (130, y), (220, y), width=14, dash=20, gap=14)
    _save_icon(img, "reason-no-access")

    # The two answers on every spot: hang a tag, or it's fine.
    img, d = _tile()
    d.polygon([(176, 150), (226, 96), (286, 96), (336, 150), (336, 420), (176, 420)], fill=RED, outline=BLACK)
    d.line([(176, 150), (226, 96), (286, 96), (336, 150), (336, 420), (176, 420), (176, 150)], fill=BLACK, width=10)
    d.ellipse((238, 116, 274, 152), fill=(250, 248, 240, 255), outline=BLACK, width=6)
    d.rectangle((244, 200, 268, 320), fill=(255, 255, 255, 255))
    d.ellipse((240, 344, 272, 376), fill=(255, 255, 255, 255))
    _save_icon(img, "choice-tag")

    img, d = _tile()
    d.ellipse((96, 96, 416, 416), fill=SAFETY_GREEN + (255,), outline=BLACK, width=10)
    _line(d, [(176, 262), (234, 322), (344, 196)], fill=(255, 255, 255, 255), width=40)
    _save_icon(img, "choice-ok")


if __name__ == "__main__":
    stencil_hole()
    tag_anchor()
    sign_level_six()
    sign_l6()
    banner()
    danger_tag()
    mortar_splat()
    tag_scaffold()
    icons()
