#!/usr/bin/env python3
"""Draw the signs and surfaces for Tank Watch, the tank bay (Forge Manufacturing Lesson 13).

AI pictures garble sign text, so every sign is drawn here instead. The permit-space sign
follows the wording in 29 CFR 1910.146(c)(2) ("DANGER -- PERMIT-REQUIRED CONFINED SPACE,
DO NOT ENTER") in the ANSI Z535 danger style: a red DANGER panel over black on white.

Run from games/forge-unity:  python3 "Tools~/hazcom3d/tank_art.py"
Writes tank-*.png next to the other room art in Assets/ForgeGames/Art/Hazcom3D.
"""

from __future__ import annotations

from PIL import Image, ImageDraw, ImageFilter

from machine_art import OUT, F, grime


def centered(d: ImageDraw.ImageDraw, box, text: str, font, fill) -> None:
    x0, y0, x1, y1 = box
    w = d.textlength(text, font=font)
    asc, desc = font.getmetrics()
    d.text(((x0 + x1 - w) / 2, (y0 + y1 - asc - desc) / 2), text, font=font, fill=fill)


def permit_sign(name: str, spanish: bool = False) -> None:
    """The posted sign on Tank 4's head. One English sign; a bilingual plant would hang
    a second, so the Spanish version is drawn too for a later Spanish room."""
    w, h = 1200, 800
    im = Image.new("RGBA", (w, h), (250, 250, 248, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, h - 1], outline=(20, 20, 20, 255), width=14)
    d.rectangle([14, 14, w - 15, 250], fill=(0, 0, 0, 255))
    # Z535 danger header: white-bordered red oval with the word DANGER.
    d.rounded_rectangle([90, 40, w - 90, 225], radius=90, fill=(200, 16, 30, 255), outline=(255, 255, 255, 255), width=8)
    centered(d, (90, 40, w - 90, 225), "PELIGRO" if spanish else "DANGER", F(140), (255, 255, 255, 255))
    lines = (["ESPACIO CONFINADO", "QUE REQUIERE PERMISO", "NO ENTRE"] if spanish
             else ["PERMIT-REQUIRED", "CONFINED SPACE", "DO NOT ENTER"])
    sizes = [96, 96, 132]
    y = 290
    for text, size in zip(lines, sizes):
        centered(d, (20, y, w - 20, y + size + 30), text, F(size), (15, 15, 15, 255))
        y += size + 46
    grime(im, 0.35, 41).save(OUT / f"{name}.png")


def tank_number() -> None:
    """Stencilled tank number, so Ray and the questions can say "Tank Four"."""
    im = Image.new("RGBA", (600, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    centered(d, (0, 0, 600, 300), "T-4", F(230), (240, 240, 235, 235))
    im.save(OUT / "tank-number.png")


def opening(name: str, size: tuple[int, int], round_: bool) -> None:
    """The dark inside of an opening: black in the middle fading a little toward the rim,
    so a manway or an open pit reads as deep rather than painted on."""
    w, h = size
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i in range(24):
        inset = i * min(w, h) / 70
        shade = max(4, 46 - i * 2)
        rect = [inset, inset, w - inset, h - inset]
        (d.ellipse if round_ else d.rectangle)(rect, fill=(shade, shade, shade + 2, 255))
    im = im.filter(ImageFilter.GaussianBlur(3))
    if round_:
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, w - 1, h - 1], fill=255)
        im.putalpha(mask)
    im.save(OUT / f"{name}.png")


def hazard_stripe() -> None:
    """Yellow and black barricade tape, tiled along a rope line."""
    w, h = 512, 64
    im = Image.new("RGBA", (w, h), (245, 200, 20, 255))
    d = ImageDraw.Draw(im)
    for x in range(-h, w + h, 64):
        d.polygon([(x, h), (x + 32, h), (x + 32 + h, 0), (x + h, 0)], fill=(15, 15, 15, 255))
    im.save(OUT / "tank-tape.png")


def main() -> None:
    permit_sign("tank-sign-prcs")
    permit_sign("tank-sign-prcs-es", spanish=True)
    tank_number()
    opening("tank-manway-dark", (512, 512), True)
    opening("tank-pit-dark", (512, 512), False)
    hazard_stripe()
    print("wrote tank art to", OUT)


if __name__ == "__main__":
    main()
