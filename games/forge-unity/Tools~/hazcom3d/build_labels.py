#!/usr/bin/env python3
"""Draw the labels, signs and tags for the HazCom 3D games.

Why code and not AI images: image models garble text and bend the standard symbols. Every
label here uses the official GHS pictogram artwork (UNECE, via the MIT-licensed npm package
@ghs-hazard-pictograms/assets) and the label elements 29 CFR 1910.1200(f) asks for: product
name, signal word, pictograms and hazard statements. Then a light wear pass (grime, edge
scuffs) so the labels don't look pasted onto the scanned props.

Run from games/forge-unity (needs Pillow and cairosvg, plus the unpacked npm package):
    cd /tmp && npm pack @ghs-hazard-pictograms/assets && tar xzf ghs-hazard-pictograms-assets-*.tgz
    python3 "Tools~/hazcom3d/build_labels.py" /tmp/package/assets

Writes PNGs to Assets/ForgeGames/Art/Hazcom3D/ (committed: they're small and the scenes
need them). The hazard statements match the real products' SDS classifications. The degreaser
bottle carries the fictional Northgate brand the SDS Explorer uses (CSP review 2026-12-16:
no real company's name or phone number on the training product).
"""

from __future__ import annotations

import io
import math
import random
import sys
from pathlib import Path

import cairosvg
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/package/assets")
OUT = Path(__file__).resolve().parents[2] / "Assets" / "ForgeGames" / "Art" / "Hazcom3D"
OUT.mkdir(parents=True, exist_ok=True)

FONTS = Path("/usr/share/fonts/truetype/freefont")
BOLD, REG = FONTS / "FreeSansBold.ttf", FONTS / "FreeSans.ttf"
for mac in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf"):
    if not BOLD.exists() and Path(mac).exists():
        BOLD, REG = Path(mac), Path(mac.replace(" Bold", ""))


def F(size: int, path: Path = BOLD) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


PICTO = {
    "flame": "physical_hazards_pictograms/ghs02_flammable/GHS-pictogram-flamme.svg",
    "corrosion": "physical_hazards_pictograms/ghs05_corrosive/GHS-pictogram-acid.svg",
    "exclamation": "health_hazards_pictograms/ghs07_healthhazard_hazardoustoozonelayer/GHS-pictogram-exclam.svg",
    "health_hazard": "health_hazards_pictograms/ghs08_serioushealthhazard/GHS-pictogram-silhouette.svg",
}
SAFETY_GREEN, SAFETY_RED, SAFETY_ORANGE = "#008a4b", "#c8102e", "#ff6a13"


def svg(key: str, px: int) -> Image.Image:
    png = cairosvg.svg2png(url=str(SRC / PICTO[key]), output_width=px, output_height=px)
    return Image.open(io.BytesIO(png)).convert("RGBA")


def wrap(d: ImageDraw.ImageDraw, text: str, font, width: float) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if d.textlength(t, font=font) <= width:
            cur = t
        else:
            lines.append(cur)
            cur = word
    return lines + ([cur] if cur else [])


def worn(im: Image.Image, amount: float = 1.0, seed: int = 1) -> Image.Image:
    """Grime, a little fading and scuffed edges, so a printed label sits on a used prop."""
    rnd = random.Random(seed)
    im = im.convert("RGBA")
    w, h = im.size
    # Fine speckle plus a soft darkening toward the edges, like handling and dust.
    grime = Image.effect_noise((w // 4, h // 4), 40).resize((w, h), Image.BILINEAR)
    grime = grime.filter(ImageFilter.GaussianBlur(2)).point(lambda v: max(0, v - 150) * 2)
    edge = Image.new("L", (w, h), 0)
    ImageDraw.Draw(edge).rectangle([w * 0.08, h * 0.1, w * 0.92, h * 0.9], fill=255)
    edge = edge.filter(ImageFilter.GaussianBlur(min(w, h) * 0.12)).point(lambda v: 255 - v)
    grime = Image.composite(Image.new("L", (w, h), 255), grime, edge.point(lambda v: v // 3))
    dirt = Image.new("RGBA", (w, h), (80, 70, 55, 0))
    dirt.putalpha(grime.point(lambda v: int(v * 0.28 * amount)))
    im = Image.alpha_composite(im, dirt)
    # Scuffed edges: knock a few bites out of the alpha along the border.
    alpha = im.getchannel("A")
    ad = ImageDraw.Draw(alpha)
    for _ in range(int(25 * amount)):
        side = rnd.randrange(4)
        x = rnd.randrange(w) if side < 2 else (0 if side == 2 else w)
        y = rnd.randrange(h) if side >= 2 else (0 if side == 0 else h)
        r = rnd.randrange(3, 10)
        ad.ellipse([x - r, y - r, x + r, y + r], fill=0)
    im.putalpha(alpha)
    return im


def ghs_label(name: str, product: str, word: str, pictos: list[str], hazards: list[str],
              precautions: list[str], supplier: str, size=(1200, 640), seed=1) -> None:
    """A GHS label: product identifier, signal word, pictograms, hazard statements,
    precautions and supplier (1910.1200(f)(1))."""
    w, h = size
    im = Image.new("RGBA", (w, h), "white")
    d = ImageDraw.Draw(im)
    d.rectangle([5, 5, w - 6, h - 6], outline="black", width=5)
    d.text((36, 26), product, font=F(78), fill="black")
    px = 230
    for i, key in enumerate(pictos):
        p = svg(key, px)
        im.paste(p, (36 + i * (px + 14), 130), p)
    x = 36 + len(pictos) * (px + 14) + 20
    d.text((x, 140), word, font=F(82), fill="black")
    y = 240
    for line in hazards:
        for part in wrap(d, line, F(36), w - x - 30):
            d.text((x, y), part, font=F(36), fill="black")
            y += 42
    y = max(y, 130 + px) + 24
    for line in precautions:
        for part in wrap(d, line, F(30, REG), w - 72):
            d.text((36, y), part, font=F(30, REG), fill="black")
            y += 36
    d.text((36, h - 58), supplier, font=F(26, REG), fill="#333")
    worn(im, 0.8, seed).save(OUT / name)


def danger_tag() -> None:
    """OSHA 1910.145(f)(5): DANGER tag, red oval on black, white body."""
    w, h = 512, 1024
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=28, fill="white", outline="#222", width=4)
    d.rectangle([4, 120, w - 5, 380], fill="black")
    d.ellipse([40, 150, w - 40, 350], fill=SAFETY_RED, outline="white", width=8)
    t = "DANGER"
    d.text(((w - d.textlength(t, font=F(78))) / 2, 206), t, font=F(78), fill="white")
    d.ellipse([w / 2 - 34, 30, w / 2 + 34, 98], fill="#ddd", outline="#888", width=6)  # grommet
    d.ellipse([w / 2 - 18, 46, w / 2 + 18, 82], fill=(0, 0, 0, 0))
    for i, line in enumerate(["DO NOT", "USE"]):
        d.text(((w - d.textlength(line, font=F(84))) / 2, 420 + i * 96), line, font=F(84), fill="black")
    for i, label in enumerate(["Hazard:", "By:", "Date:"]):
        y = 680 + i * 100
        d.text((40, y), label, font=F(40, REG), fill="black")
        d.line([180 if i == 0 else 120, y + 44, w - 40, y + 44], fill="black", width=3)
    worn(im, 0.4, 7).save(OUT / "danger-tag.png")


def sds_sign() -> None:
    w, h = 1200, 400
    im = Image.new("RGBA", (w, h), SAFETY_GREEN)
    d = ImageDraw.Draw(im)
    d.rectangle([14, 14, w - 15, h - 15], outline="white", width=10)
    for i, line in enumerate(["SAFETY DATA", "SHEETS"]):
        d.text(((w - d.textlength(line, font=F(130))) / 2, 50 + i * 150), line, font=F(130), fill="white")
    worn(im, 0.5, 3).save(OUT / "sign-sds.png")


def extinguisher_sign() -> None:
    """Fire equipment location sign: white on red (ANSI Z535.2 / NFPA 170 style)."""
    w, h = 600, 800
    im = Image.new("RGBA", (w, h), SAFETY_RED)
    d = ImageDraw.Draw(im)
    for i, line in enumerate(["FIRE", "EXTIN-", "GUISHER"]):
        d.text(((w - d.textlength(line, font=F(120))) / 2, 60 + i * 150), line, font=F(120), fill="white")
    ax, ay = w / 2, 640
    d.polygon([(ax - 60, ay - 90), (ax + 60, ay - 90), (ax + 60, ay), (ax + 120, ay), (ax, ay + 110),
               (ax - 120, ay), (ax - 60, ay)], fill="white")
    worn(im, 0.5, 21).save(OUT / "sign-extinguisher.png")
    # The plate on the extinguisher's floor stand (covers the scanned model's own text).
    w, h = 810, 300
    im = Image.new("RGBA", (w, h), SAFETY_RED)
    d = ImageDraw.Draw(im)
    t = "FIRE EXTINGUISHER"
    d.text(((w - d.textlength(t, font=F(84))) / 2, (h - 84) / 2 - 6), t, font=F(84), fill="white")
    worn(im, 0.8, 22).save(OUT / "plate-extinguisher.png")


def z535(name: str, word: str, color: str, lines: list[str], size=(900, 480), text_color="black") -> None:
    """ANSI Z535.4-style safety sign: signal-word panel on top, message below."""
    w, h = size
    im = Image.new("RGBA", (w, h), "white")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, 170], fill="black" if color == SAFETY_RED else color)
    if color == SAFETY_RED:
        d.ellipse([60, 20, w - 60, 150], fill=SAFETY_RED)
    # Safety alert symbol: triangle with an exclamation mark.
    tx = 70 if color != SAFETY_RED else 110
    d.polygon([(tx, 140), (tx + 70, 30), (tx + 140, 140)], fill="black" if color != SAFETY_RED else "white")
    d.rectangle([tx + 64, 60, tx + 76, 112], fill=color if color != SAFETY_RED else SAFETY_RED)
    d.rectangle([tx + 64, 120, tx + 76, 132], fill=color if color != SAFETY_RED else SAFETY_RED)
    d.text((tx + 170, 38), word, font=F(108), fill=text_color if color != SAFETY_RED else "white")
    y = 200
    for line in lines:
        for part in wrap(d, line, F(56), w - 80):
            d.text(((w - d.textlength(part, font=F(56))) / 2, y), part, font=F(56), fill="black")
            y += 66
    d.rectangle([3, 3, w - 4, h - 4], outline="black", width=6)
    worn(im, 0.7, len(name)).save(OUT / name)


GLOVES = [
    ("nitrile", "NITRILE", "#2f6fd1", ["Disposable exam-style", "0.12 mm (5 mil)", "Short cuff"]),
    ("butyl", "BUTYL RUBBER", "#222222", ["Chemical gauntlet", "0.35 mm (14 mil)", "14 in long cuff"]),
    ("neoprene", "NEOPRENE", "#2e4a32", ["Chemical gauntlet", "0.45 mm (18 mil)", "13 in cuff"]),
    ("viton", "VITON", "#1a1a1a", ["Fluoroelastomer gauntlet", "0.30 mm (12 mil)", "Red cuff band"]),
    ("latex", "NATURAL RUBBER (LATEX)", "#d9c9a3", ["Disposable", "Thin, powder-free", "Short cuff"]),
    ("cotton", "COTTON KNIT", "#efefe8", ["General work glove", "Absorbent", "Not for chemicals"]),
    ("leather", "LEATHER DRIVER", "#a8743f", ["Cowhide", "Abrasion and grip", "Not for chemicals"]),
    ("cut", "CUT-RESISTANT A4", "#7d8287", ["HPPE knit, coated palm", "ANSI/ISEA 105 cut level A4", "Not for chemicals"]),
]


def glove_cards() -> None:
    for gid, title, color, lines in GLOVES:
        w, h = 1024, 512
        im = Image.new("RGBA", (w, h), "#f4f2ec")
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, w - 1, 120], fill=color)
        light = color in ("#d9c9a3", "#efefe8")
        fit = 72
        while d.textlength(title, font=F(fit)) > w - 60:
            fit -= 4
        d.text((30, (120 - fit) / 2), title, font=F(fit), fill="black" if light else "white")
        for i, line in enumerate(lines):
            d.text((30, 160 + i * 92), line, font=F(64 if i == 0 else 56, BOLD if i == 0 else REG), fill="black")
        d.rectangle([2, 2, w - 3, h - 3], outline="#555", width=4)
        worn(im, 0.6, len(gid)).save(OUT / f"glove-{gid}.png")
    # The "no gloves" bin: same size, red, a rule not a product.
    w, h = 1024, 512
    im = Image.new("RGBA", (w, h), "white")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, 120], fill=SAFETY_RED)
    d.text((30, 24), "NO GLOVES", font=F(72), fill="white")
    for i, line in enumerate(["Rotating equipment:", "gloves off, rings off,", "sleeves rolled or buttoned"]):
        d.text((30, 160 + i * 92), line, font=F(58, BOLD if i == 0 else REG), fill="black")
    d.rectangle([2, 2, w - 3, h - 3], outline=SAFETY_RED, width=8)
    worn(im, 0.6, 99).save(OUT / "glove-none.png")


def puddle() -> None:
    """A wet stain for the leaking drum: dark, glossy in the shader, soft alpha edge."""
    rnd = random.Random(5)
    w = h = 512
    mask = Image.new("L", (w, h))
    md = ImageDraw.Draw(mask)
    for _ in range(26):
        x, y = rnd.randrange(140, 370), rnd.randrange(160, 350)
        r = rnd.randrange(30, 90)
        md.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=255)
    md.ellipse([230, 40, 270, 200], fill=255)  # the run down from the drum
    mask = mask.filter(ImageFilter.GaussianBlur(10)).point(lambda v: min(255, int(v * 0.85)))
    im = Image.new("RGBA", (w, h), (22, 20, 16, 0))
    im.putalpha(mask)
    im.save(OUT / "puddle.png")


def scrawl() -> None:
    """Marker on the milk jug: someone's idea of a label."""
    w, h = 512, 256
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    font = F(78, FONTS / "FreeSansBoldOblique.ttf") if (FONTS / "FreeSansBoldOblique.ttf").exists() else F(78)
    d.text((24, 40), "BLUE", font=font, fill=(20, 20, 30, 235))
    d.text((60, 130), "STUFF??", font=font, fill=(20, 20, 30, 235))
    im.rotate(-6, resample=Image.BICUBIC).save(OUT / "jug-scrawl.png")


def banner() -> None:
    """The Trainovations vinyl banner on the back wall (Jay, 2026-12-16: "put Trainovations
    logo branded on a wall ... or a banner"). The logo is cut from the intro poster
    (libs/ui/src/assets/forge/intro/trainovations-intro-poster.webp) and feathered into a
    navy matched to the poster, so the cut doesn't show. Logo only: no tagline we'd be
    putting words in the brand's mouth with."""
    cut = Image.open(Path(__file__).with_name("trainovations-logo.png")).convert("RGB")
    # Room to feather on the sides without fading the end of the wordmark.
    logo = Image.new("RGB", (cut.width + 240, cut.height), cut.getpixel((2, cut.height // 2)))
    logo.paste(cut, (120, 0))
    W, H = 2400, 640
    bg = (20, 23, 28)
    im = Image.new("RGB", (W, H), bg)
    scale = (H * 0.74) / logo.height
    logo = logo.resize((int(logo.width * scale), int(logo.height * scale)), Image.LANCZOS)
    # Feather the cut: full strength in the middle, fading to the banner navy at the edges.
    mask = Image.new("L", logo.size, 0)
    ImageDraw.Draw(mask).rectangle([70, 40, logo.width - 70, logo.height - 40], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(30))
    im.paste(logo, ((W - logo.width) // 2, (H - logo.height) // 2), mask)
    d = ImageDraw.Draw(im)
    # Hemmed edge and brass grommets, so it reads as a hung banner, not a screen.
    d.rectangle([0, 0, W - 1, H - 1], outline=(10, 12, 15), width=12)
    for x in (44, W // 2, W - 44):
        for y in (44, H - 44):
            d.ellipse([x - 16, y - 16, x + 16, y + 16], fill=(176, 150, 92))
            d.ellipse([x - 8, y - 8, x + 8, y + 8], fill=(30, 30, 30))
    # A gentle sag between the grommets: the middle of the drop catches a little less light.
    shade = Image.new("L", (W, H))
    sd = ImageDraw.Draw(shade)
    for y in range(H):
        sd.line([(0, y), (W, y)], fill=int(40 * (1 - abs(y - H * 0.55) / (H * 0.55))))
    im = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), im, shade)
    im.save(OUT / "banner-trainovations.png")


# --- Label Check (Lesson 2, 3D): labels sized to be read on a bottle in a close-up ---------

def ghs_tall(name: str, product: str, word: str, pictos: list[str], hazards: list[str],
             footer: str, size=(800, 900), seed=1, wear=0.8) -> Image.Image:
    """A label laid out for a narrow container (spray bottle, jug): name, pictograms,
    signal word, hazard statements, then who made it. Big type, because the learner
    reads it from about a foot away in the close-up. Returns the image (also saved)."""
    w, h = size
    im = Image.new("RGBA", (w, h), "white")
    d = ImageDraw.Draw(im)
    d.rectangle([5, 5, w - 6, h - 6], outline="black", width=6)
    y = 26
    for part in wrap(d, product, F(76), w - 60):
        d.text((30, y), part, font=F(76), fill="black")
        y += 84
    y += 8
    px = min(250, (w - 60 - 20 * (len(pictos) - 1)) // max(1, len(pictos)))
    for i, key in enumerate(pictos):
        pic = svg(key, px)
        im.paste(pic, (30 + i * (px + 20), y), pic)
    y += (px if pictos else 0) + 14
    d.text((30, y), word, font=F(96), fill="black")
    y += 112
    for line in hazards:
        for part in wrap(d, line, F(44), w - 60):
            d.text((30, y), part, font=F(44), fill="black")
            y += 52
    d.text((30, h - 54), footer, font=F(28, REG), fill="#333")
    im = worn(im, wear, seed)
    im.save(OUT / name)
    return im


def torn(src: Image.Image, name: str, seed=7) -> None:
    """The same label after a year of hands and spills: torn away down to a ragged strip
    and what is left washed out, so the name, signal word and hazards can't be read."""
    rnd = random.Random(seed)
    w, h = src.size
    alpha = src.getchannel("A").copy()
    ad = ImageDraw.Draw(alpha)
    # Ragged tear running down-left to right, removing name, pictogram and signal word
    # on most of the width.
    pts, x = [(0, 0), (w, 0)], w
    while x > 0:
        pts.append((x, int(h * (0.66 + 0.14 * (x / w)) + rnd.randrange(-26, 26))))
        x -= rnd.randrange(30, 70)
    pts.append((0, int(h * 0.68)))
    ad.polygon(pts, fill=0)
    faded = Image.blend(src.convert("RGB"), Image.new("RGB", (w, h), (236, 232, 220)), 0.8)
    # A long brown run mark across what is left of the hazard statements.
    stain = Image.new("L", (w, h), 0)
    ImageDraw.Draw(stain).polygon([(w * 0.2, 0), (w * 0.42, 0), (w * 0.5, h), (w * 0.24, h)], fill=150)
    stain = stain.filter(ImageFilter.GaussianBlur(28))
    faded = Image.composite(Image.new("RGB", (w, h), (150, 120, 80)), faded, stain)
    out = faded.convert("RGBA")
    out.putalpha(alpha)
    out.save(OUT / name)


def marker(name: str, text: str, size=(512, 300), seed=3) -> None:
    """Black marker straight on the container: not a label (no name, no hazards)."""
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    font = F(190, FONTS / "FreeSansBoldOblique.ttf") if (FONTS / "FreeSansBoldOblique.ttf").exists() else F(190)
    d.text((60, 40), text, font=font, fill=(15, 15, 20, 235))
    im.rotate(-4, resample=Image.BICUBIC).save(OUT / name)


def sticky(name: str, lines: list[str]) -> None:
    """A yellow sticky note left on the bench."""
    w = h = 400
    im = Image.new("RGBA", (w, h), (252, 230, 90, 255))
    d = ImageDraw.Draw(im)
    font = F(64, FONTS / "FreeSansBoldOblique.ttf") if (FONTS / "FreeSansBoldOblique.ttf").exists() else F(64)
    for i, line in enumerate(lines):
        d.text((34, 60 + i * 86), line, font=font, fill=(30, 40, 120))
    shade = Image.new("L", (w, h))
    ImageDraw.Draw(shade).rectangle([0, 0, w, 40], fill=40)
    im = Image.composite(Image.new("RGBA", (w, h), (200, 170, 40, 255)), im, shade)
    im.save(OUT / name)


SDS_CHART = [
    # (product, signal word, pictograms) as section 2 of each SDS gives them.
    ("Industrial Degreaser", "DANGER", ["corrosion"]),
    ("Isopropyl Alcohol 99%", "DANGER", ["flame", "exclamation"]),
    ("Sodium Hydroxide 25%", "DANGER", ["corrosion"]),
    ("Mineral Spirits", "DANGER", ["flame", "health_hazard"]),
]


def sds_chart() -> None:
    """The wall chart over the label bench: what section 2 of each SDS says, so the
    learner checks the label against the SDS, not against memory."""
    w, h = 1600, 1000
    im = Image.new("RGBA", (w, h), "white")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, 120], fill=SAFETY_GREEN)
    d.text((40, 22), "CHECK THE LABEL AGAINST THE SDS", font=F(72), fill="white")
    d.text((40, 140), "Section 2 of each SDS says:", font=F(46, REG), fill="black")
    y = 210
    for product, word, pictos in SDS_CHART:
        d.line([(40, y - 8), (w - 40, y - 8)], fill="#999", width=3)
        d.text((40, y + 34), product, font=F(56), fill="black")
        d.text((820, y + 34), word, font=F(56), fill="black")
        for i, key in enumerate(pictos):
            pic = svg(key, 130)
            im.paste(pic, (1150 + i * 150, y), pic)
        y += 150
    d.text((40, h - 150), "Every label needs the product name and its hazards.", font=F(40), fill="black")
    d.text((40, h - 92), "HazCom does not require an NFPA diamond or an expiry date.", font=F(40, REG), fill="black")
    worn(im, 0.5, 21).save(OUT / "sign-sds-chart.png")


def eyewash_sign() -> None:
    """Emergency equipment location sign: white on safety green (ANSI Z535.2 style),
    over the eyewash station in the Eyewash Drill room."""
    w, h = 900, 500
    im = Image.new("RGBA", (w, h), SAFETY_GREEN)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([14, 14, w - 15, h - 15], 18, outline="white", width=8)
    # A simple eye with spray under it, drawn rather than borrowed.
    cx, cy = 200, 210
    d.ellipse([cx - 120, cy - 62, cx + 120, cy + 62], outline="white", width=14)
    d.ellipse([cx - 42, cy - 42, cx + 42, cy + 42], fill="white")
    for i in range(-3, 4):
        d.line([(cx + i * 28, cy + 100), (cx + i * 40, cy + 160)], fill="white", width=10)
    for i, line in enumerate(["EMERGENCY", "EYEWASH", "STATION"]):
        d.text((370, 100 + i * 105), line, font=F(76), fill="white")
    worn(im, 0.4, 41).save(OUT / "sign-eyewash.png")


def label_check() -> None:
    eco = "Workplace label · made in-house"
    ex = "Example Chemical Co. · 555-0100"
    # Right: the in-house degreaser label and both IPA spray labels match the chart.
    ghs_tall("lc-degreaser-ok.png", "INDUSTRIAL DEGREASER", "DANGER", ["corrosion"],
             ["Causes severe skin burns and eye damage."], eco, seed=31)
    ghs_tall("lc-ipa-ok.png", "ISOPROPYL ALCOHOL 99%", "DANGER", ["flame", "exclamation"],
             ["Highly flammable liquid and vapor.", "Causes serious eye irritation."], ex, seed=32)
    naoh = ghs_tall("lc-naoh-ok.png", "SODIUM HYDROXIDE 25%", "DANGER", ["corrosion"],
                    ["Causes severe skin burns and eye damage."], ex, seed=33, wear=1.6)
    # Wrong: the signal word plays the hazard down (the SDS says DANGER).
    ghs_tall("lc-degreaser-warning.png", "INDUSTRIAL DEGREASER", "WARNING", ["corrosion"],
             ["Causes severe skin burns and eye damage."], eco, seed=34)
    # Wrong: the flame and the fire hazard are missing, the label only warns about eyes.
    ghs_tall("lc-ipa-no-flame.png", "ISOPROPYL ALCOHOL 99%", "DANGER", ["exclamation"],
             ["Causes serious eye irritation.", "May cause drowsiness or dizziness."], ex, seed=35)
    torn(naoh, "lc-naoh-torn.png")
    marker("lc-can-ms.png", "MS")
    sticky("lc-sticky.png", ["for 2nd", "shift  - J"])
    sds_chart()


def spill_bay() -> None:
    """Spill Bay 1 decals: the floor drain, its rubber cover from the spill kit, an
    absorbent sock ring, the spreading degreaser pool, the spill kit's drum label and
    the "for 2nd shift" note on the unlabeled spray bottle."""
    # Floor drain: a square cast grate with slots, set in the concrete.
    w = h = 512
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([40, 40, w - 41, h - 41], fill=(58, 58, 60, 255), outline=(35, 35, 37, 255), width=14)
    for i in range(9):
        x = 90 + i * 38
        d.rounded_rectangle([x, 90, x + 18, h - 91], 8, fill=(12, 12, 13, 255))
    worn(im, 0.8, 51).save(OUT / "floor-drain.png")
    # Drain cover: a black rubber mat, a little bigger than the grate.
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([10, 10, w - 11, h - 11], 40, fill=(24, 24, 26, 255))
    d.rounded_rectangle([36, 36, w - 37, h - 37], 30, outline=(40, 40, 44, 255), width=6)
    im.save(OUT / "drain-cover.png")
    # Absorbent sock ring: a fat gray-white tube laid in a loop.
    w, h = 1024, 640
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([40, 40, w - 41, h - 41], outline=(196, 198, 194, 255), width=58)
    d.ellipse([58, 58, w - 59, h - 59], outline=(170, 172, 168, 255), width=8)
    rnd = random.Random(9)
    for _ in range(40):  # the mesh's stitching
        a = rnd.random() * 6.283
        cx, cy = w / 2 + (w / 2 - 69) * math.cos(a), h / 2 + (h / 2 - 69) * math.sin(a)
        d.line([(cx - 10, cy - 10), (cx + 10, cy + 10)], fill=(150, 152, 148, 255), width=4)
    im.save(OUT / "sock-ring.png")
    # The degreaser pool: thin, faintly blue, glossy in the shader.
    rnd = random.Random(12)
    w, h = 1024, 512
    mask = Image.new("L", (w, h))
    md = ImageDraw.Draw(mask)
    for _ in range(40):
        x, y = rnd.randrange(120, 900), rnd.randrange(150, 360)
        r = rnd.randrange(40, 110)
        md.ellipse([x - r, y - r * 0.6, x + r, y + r * 0.6], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(12)).point(lambda v: min(255, int(v * 0.8)))
    im = Image.new("RGBA", (w, h), (30, 40, 52, 0))
    im.putalpha(mask)
    im.save(OUT / "spill-pool.png")
    # Spill kit drum label.
    w, h = 900, 520
    im = Image.new("RGBA", (w, h), (250, 204, 21, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([12, 12, w - 13, h - 13], outline="black", width=10)
    d.text((70, 60), "SPILL KIT", font=F(150), fill="black")
    for i, line in enumerate(["Absorbent socks & pads", "Drain cover · disposal bags",
                              "For trained responders"]):
        d.text((74, 250 + i * 76), line, font=F(54, REG), fill="black")
    worn(im, 0.6, 53).save(OUT / "spill-kit.png")
    sticky("spill-note.png", ["for 2nd", "shift"])


def main() -> None:
    eco = "Northgate Chemical Co. · Springfield, IL · (312) 555-0100"
    ghs_label("label-degreaser-bottle.png", "INDUSTRIAL DEGREASER", "DANGER", ["corrosion"],
              ["Causes severe skin burns and eye damage.", "May be corrosive to metals."],
              ["Wear gloves, goggles and a face shield. Do not breathe mist.",
               "Eyes: rinse with water for 15 minutes at the eyewash. Get medical help."],
              "Workplace label · from Northgate Industrial Degreaser · SDS in the binder", seed=11)
    ghs_label("label-naoh-25.png", "SODIUM HYDROXIDE 25%", "DANGER", ["corrosion"],
              ["Causes severe skin burns and eye damage.", "May be corrosive to metals."],
              ["Wear neoprene gloves, splash goggles and a face shield.",
               "Store below eye level, away from acids and aluminum."],
              "Example Chemical Co. · 555-0100", seed=12)
    ghs_label("label-drain-acid.png", "ACID DRAIN OPENER", "DANGER", ["corrosion"],
              ["Causes severe skin burns and eye damage.", "Contains sulfuric acid."],
              ["Never mix with bleach or other drain cleaners: toxic gas.",
               "Store away from bleach, caustics and metals."],
              "Example Chemical Co. · 555-0100", size=(900, 640), seed=13)
    ghs_label("label-ipa-drum.png", "ISOPROPYL ALCOHOL 99%", "DANGER", ["flame", "exclamation"],
              ["Highly flammable liquid and vapor.", "Causes serious eye irritation.",
               "May cause drowsiness or dizziness."],
              ["Keep away from heat, sparks and open flames. Keep closed. Ground and bond."],
              "Example Chemical Co. · 555-0100", seed=14)
    ghs_label("label-mineral-spirits.png", "MINERAL SPIRITS", "DANGER", ["flame", "health_hazard"],
              ["Flammable liquid and vapor.", "May be fatal if swallowed and enters airways."],
              ["Keep away from heat and sparks. Keep closed.", "If swallowed: do NOT induce vomiting."],
              "Example Chemical Co. · 555-0100", seed=15)
    danger_tag()
    sds_sign()
    extinguisher_sign()
    z535("sign-drill-press.png", "WARNING", SAFETY_ORANGE,
         ["Rotating spindle.", "NO GLOVES, loose sleeves or jewelry."])
    glove_cards()
    puddle()
    scrawl()
    banner()
    label_check()
    eyewash_sign()
    spill_bay()
    print("labels written to", OUT)


if __name__ == "__main__":
    main()
