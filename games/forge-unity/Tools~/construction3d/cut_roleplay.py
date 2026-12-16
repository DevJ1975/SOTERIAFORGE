#!/usr/bin/env python3
"""Cut out the "Your Call" role-play photos (white-background ElevenLabs renders) into
alpha PNGs: the cast (Dani, Hector the foreman, Marco) and the photo choice cards.

Usage: python3 cut_roleplay.py <Art/Construction3D/roleplay dir> <folder with *-source.png>
The sources (flow 3vd1JWDyVt49ogl7KggR) live in project files construction/photos/roleplay/.

Like cut_photos.py, near-white unsaturated pixels go clear, but only where they join
the border (a flood fill), plus an automatic crop to what's left, so a 16:9 render with a figure in the
middle becomes a tight portrait. Why cut the cards too: a learner who can't read well
reads the picture, so the picture should be the whole card, with no white box round it.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

CAST = {"dani", "foreman", "marco"}
# Gear-only pictures: no white hard hat to protect, but white gaps inside the rails and
# webbing that a fill from the border never reaches, so these use the plain threshold.
GEAR = {"card-guardrail", "card-ladder-good", "card-rail-tieoff", "card-check-harness"}


def cut(src: Path, dst: Path, longest: int, enclosed: bool = False) -> None:
    im = Image.open(src).convert("RGB")
    a = np.asarray(im).astype(np.float32)
    lo = a.min(axis=2)
    spread = a.max(axis=2) - lo
    # Unlike cut_photos.py, only the white that joins the border goes clear: Dani's new
    # white hard hat is as white as the backdrop, and a plain threshold cuts it away.
    near = ((lo >= 232) & (spread <= 18)).astype(np.uint8) * 255
    fill = Image.fromarray(near, "L").copy()  # a copy: floodfill needs its own pixels
    w, h = fill.size
    for x in range(0, w, 4):
        for y in (0, h - 1):
            if fill.getpixel((x, y)) == 255:
                ImageDraw.floodfill(fill, (x, y), 128)
    for y in range(0, h, 4):
        for x in (0, w - 1):
            if fill.getpixel((x, y)) == 255:
                ImageDraw.floodfill(fill, (x, y), 128)
    background = np.asarray(fill) == 128
    if enclosed:
        background = near > 0
    mask = Image.fromarray(np.where(background, 0, 255).astype(np.uint8))
    # Pull the edge in a pixel, then soften it, so no white fringe shows on grey concrete.
    mask = mask.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    alpha = np.asarray(mask)
    ys, xs = np.where(alpha > 24)
    pad = 12
    box = (max(0, xs.min() - pad), max(0, ys.min() - pad), min(w, xs.max() + pad), min(h, ys.max() + pad))
    out = Image.fromarray(np.dstack([a, alpha]).astype(np.uint8), "RGBA").crop(box)
    scale = longest / max(out.size)
    if scale < 1:
        out = out.resize((round(out.width * scale), round(out.height * scale)), Image.LANCZOS)
    out.save(dst, optimize=True)
    print(dst.name, out.size, f"aspect {out.width / out.height:.3f}")


if __name__ == "__main__":
    dst_dir, src_dir = Path(sys.argv[1]), Path(sys.argv[2])
    dst_dir.mkdir(parents=True, exist_ok=True)
    for src in sorted(src_dir.glob("*-source.png")):
        name = src.name[: -len("-source.png")]
        cut(src, dst_dir / f"{name}.png", 1024 if name in CAST else 512, enclosed=name in GEAR)
