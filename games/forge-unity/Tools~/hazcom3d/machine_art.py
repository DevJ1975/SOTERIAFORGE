#!/usr/bin/env python3
"""Draw the signs, stickers and surfaces for the Guard Check machine line (Lesson 8).

Same reason as build_labels.py: image models garble text and numbers, so anything with
words or a scale on it is drawn here. None of it asks the learner to read a number: the
regulator gauge reads by colour (a green band up to the safe range, red beyond it, the
needle well into the red), which is how you'd judge it from a step back on the floor.

Run from games/forge-unity (needs Pillow only):
    python3 "Tools~/hazcom3d/machine_art.py"

Writes PNGs to Assets/ForgeGames/Art/Hazcom3D/ with an "mg-" prefix (machine guarding).
The operator cut-out (mg-operator-gloves.png) is an ElevenLabs photo with its background
removed; it isn't drawn here.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parents[2] / "Assets" / "ForgeGames" / "Art" / "Hazcom3D"
OUT.mkdir(parents=True, exist_ok=True)

FONTS = Path("/usr/share/fonts/truetype/freefont")
BOLD, REG = FONTS / "FreeSansBold.ttf", FONTS / "FreeSans.ttf"
for mac in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf"):
    if not BOLD.exists() and Path(mac).exists():
        BOLD, REG = Path(mac), Path(mac.replace(" Bold", ""))


def F(size: int, path: Path = BOLD) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def grime(im: Image.Image, amount: float, seed: int) -> Image.Image:
    """Shop wear: soft dark smudges and a few light scratches, kept inside the art's alpha."""
    rnd = random.Random(seed)
    w, h = im.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(int(30 * amount)):
        x, y, r = rnd.randrange(w), rnd.randrange(h), rnd.randrange(w // 30 + 4, w // 8 + 8)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(20, 18, 15, rnd.randrange(10, 40)))
    layer = layer.filter(ImageFilter.GaussianBlur(w / 60))
    d = ImageDraw.Draw(layer)
    for _ in range(int(25 * amount)):
        x, y = rnd.randrange(w), rnd.randrange(h)
        a = rnd.random() * math.pi
        ln = rnd.randrange(w // 20, w // 6)
        d.line([(x, y), (x + ln * math.cos(a), y + ln * math.sin(a))], fill=(230, 225, 215, 70), width=2)
    out = Image.alpha_composite(im, layer)
    out.putalpha(im.getchannel("A"))
    return out


def gauge_red() -> None:
    """Regulator gauge face, needle well into the red. The green band is the safe range
    for blowing off chips (under 30 psi); no numbers are needed to read it."""
    s = 512
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = s / 2
    d.ellipse([8, 8, s - 9, s - 9], fill=(238, 236, 228, 255), outline=(30, 30, 30, 255), width=16)
    # Dial from 225 degrees (bottom left, zero) clockwise to -45 (bottom right, full scale).
    start, sweep = 225, 270
    def ang(frac):
        return math.radians(start - sweep * frac)
    box = [70, 70, s - 71, s - 71]
    # PIL arcs run clockwise from 3 o'clock in screen degrees.
    def arc(f0, f1, color):
        a0 = -math.degrees(ang(f0))
        a1 = -math.degrees(ang(f1))
        d.arc(box, a0, a1, fill=color, width=34)
    arc(0.0, 0.2, (20, 150, 60, 255))   # green: up to 30 of a 150 psi scale
    arc(0.2, 1.0, (200, 30, 35, 255))   # red beyond
    for i in range(16):
        a = ang(i / 15)
        r0, r1 = (150, 182) if i % 5 == 0 else (165, 182)
        d.line([(c + r0 * math.cos(a), c - r0 * math.sin(a)), (c + r1 * math.cos(a), c - r1 * math.sin(a))],
               fill=(25, 25, 25, 255), width=6 if i % 5 == 0 else 3)
    d.text((c, c + 110), "PSI", font=F(44), fill=(30, 30, 30, 255), anchor="mm")
    a = ang(0.6)  # about 90 psi: shop line pressure
    d.line([(c - 30 * math.cos(a), c + 30 * math.sin(a)), (c + 160 * math.cos(a), c - 160 * math.sin(a))],
           fill=(15, 15, 15, 255), width=12)
    d.ellipse([c - 22, c - 22, c + 22, c + 22], fill=(15, 15, 15, 255))
    grime(im, 0.4, 11).save(OUT / "mg-gauge-red.png")


def shop_air() -> None:
    w, h = 640, 320
    im = Image.new("RGBA", (w, h), (14, 82, 160, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([8, 8, w - 9, h - 9], outline=(255, 255, 255, 255), width=10)
    d.text((w / 2, h / 2), "SHOP AIR", font=F(120), fill="white", anchor="mm")
    grime(im, 0.5, 12).save(OUT / "mg-shop-air.png")


def interlock_sticker() -> None:
    """ANSI Z535-style safety notice on the guard door (blue NOTICE, white text)."""
    w, h = 900, 480
    im = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, 150], fill=(0, 82, 155, 255))
    d.text((w / 2, 76), "NOTICE", font=F(110), fill="white", anchor="mm")
    for i, line in enumerate(["INTERLOCKED GUARD", "Do not bypass."]):
        d.text((w / 2, 240 + i * 120), line, font=F(86 if i == 0 else 76, BOLD if i == 0 else REG),
               fill="black", anchor="mm")
    d.rectangle([4, 4, w - 5, h - 5], outline=(0, 0, 0, 255), width=8)
    grime(im, 0.5, 13).save(OUT / "mg-interlock-sticker.png")


def belt_guard() -> None:
    """The face of the belt guard: orange sheet with an expanded-metal window."""
    w, h = 560, 780
    im = Image.new("RGBA", (w, h), (240, 96, 18, 255))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([60, 80, w - 61, h - 81], 18, fill=(40, 30, 25, 255))
    for row in range(0, h, 34):
        for col in range(-1, w // 46 + 2):
            x = col * 46 + (23 if (row // 34) % 2 else 0)
            y = row
            d.polygon([(x, y), (x + 23, y + 17), (x, y + 34), (x - 23, y + 17)], outline=(240, 96, 18, 255))
    d.rounded_rectangle([60, 80, w - 61, h - 81], 18, outline=(200, 75, 12, 255), width=10)
    # Mask the mesh back to the window only.
    frame = Image.new("RGBA", (w, h), (240, 96, 18, 255))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([60, 80, w - 61, h - 81], 18, fill=255)
    frame.paste(im, (0, 0), mask)
    for x, y in [(30, 40), (w - 30, 40), (30, h - 40), (w - 30, h - 40)]:
        ImageDraw.Draw(frame).ellipse([x - 12, y - 12, x + 12, y + 12], fill=(30, 25, 20, 255))
    grime(frame, 0.8, 14).save(OUT / "mg-belt-guard.png")


def guard_scuffed() -> None:
    """The decoy: a yellow chain guard with a hard life. Dents (shading), paint worn to
    bare grey steel at the edges, boot scuffs, but whole and with all four bolt heads."""
    w, h = 420, 1000
    rnd = random.Random(15)
    im = Image.new("RGBA", (w, h), (236, 186, 20, 255))
    d = ImageDraw.Draw(im)
    for _ in range(9):  # dents: a dark crescent and a light one
        x, y, r = rnd.randrange(60, w - 60), rnd.randrange(120, h - 120), rnd.randrange(25, 60)
        d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=(170, 130, 10, 120))
        d.ellipse([x - r + 8, y - r * 0.7 + 6, x + r - 4, y + r * 0.7 - 10], fill=(250, 210, 60, 140))
    for _ in range(40):  # paint worn through to steel
        x, y = rnd.choice([rnd.randrange(0, 40), rnd.randrange(w - 40, w)]), rnd.randrange(h)
        d.ellipse([x - 10, y - 6, x + 18, y + 8], fill=(140, 140, 135, 255))
    for _ in range(14):  # boot scuffs
        x, y = rnd.randrange(w), rnd.randrange(h // 2, h)
        d.line([(x, y), (x + rnd.randrange(30, 90), y + rnd.randrange(-10, 10))], fill=(40, 35, 30, 160), width=6)
    im = im.filter(ImageFilter.GaussianBlur(1.2))
    grime(im, 1.6, 16).save(OUT / "mg-guard-scuffed.png")


def eye_sign() -> None:
    """Z535 sign by the door: eye protection in the machine area."""
    w, h = 900, 480
    im = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, 150], fill=(0, 82, 155, 255))
    d.text((w / 2, 76), "NOTICE", font=F(110), fill="white", anchor="mm")
    for i, line in enumerate(["Safety glasses", "required past this point"]):
        d.text((w / 2, 240 + i * 110), line, font=F(84 if i == 0 else 62, BOLD if i == 0 else REG),
               fill="black", anchor="mm")
    d.rectangle([4, 4, w - 5, h - 5], outline=(0, 0, 0, 255), width=8)
    grime(im, 0.4, 17).save(OUT / "mg-sign-eye.png")


def wire_mesh() -> None:
    """Welded wire guard mesh: dark wire on transparent, drawn with a cutout material."""
    w = h = 1024
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    step = 42
    for x in range(0, w + 1, step):
        d.line([(x, 0), (x, h)], fill=(30, 32, 34, 255), width=5)
    for y in range(0, h + 1, step):
        d.line([(0, y), (w, y)], fill=(30, 32, 34, 255), width=5)
    im.save(OUT / "mg-wire-mesh.png")


def floor_stripe() -> None:
    w, h = 64, 2048
    im = Image.new("RGBA", (w, h), (236, 190, 24, 235))
    grime(im, 2.5, 18).save(OUT / "mg-floor-stripe.png")


def main() -> None:
    gauge_red()
    shop_air()
    interlock_sticker()
    belt_guard()
    guard_scuffed()
    eye_sign()
    floor_stripe()
    wire_mesh()
    print("machine line art written to", OUT)


if __name__ == "__main__":
    main()
