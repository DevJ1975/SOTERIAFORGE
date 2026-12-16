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


if __name__ == "__main__":
    stencil_hole()
    tag_anchor()
    sign_level_six()
    sign_l6()
    banner()
    danger_tag()
