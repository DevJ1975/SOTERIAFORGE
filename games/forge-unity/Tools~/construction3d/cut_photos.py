"""Turn the white-background ElevenLabs photos into cut-out decals (alpha PNG).

Usage: python3 cut_photos.py <Art/Construction3D dir> <folder with the source photos>
The source photos (flow 3vd1JWDyVt49ogl7KggR) live in project files construction/photos/.
Why a threshold and not a flood fill: the harness straps enclose white gaps that a
fill from the border would never reach."""
import sys
import numpy as np
from PIL import Image, ImageFilter

def cut(src, dst, box, fade_bottom=0.0, size=None):
    im = Image.open(src).convert("RGB").crop(box)
    a = np.asarray(im).astype(np.float32)
    lo = a.min(axis=2); spread = a.max(axis=2) - lo
    # Near-white and unsaturated -> transparent, with a soft ramp so edges don't stair-step.
    white = np.clip((lo - 200) / 25, 0, 1) * np.clip((34 - spread) / 16, 0, 1)
    alpha = 1 - white
    # Pull the edge in a pixel, then soften it: the light fringe a white backdrop leaves
    # round the webbing shows up as a halo on grey concrete otherwise.
    mask = Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    alpha = np.asarray(mask).astype(np.float32) / 255
    if fade_bottom:
        h = alpha.shape[0]; start = int(h * (1 - fade_bottom))
        ramp = np.ones(h); ramp[start:] = np.linspace(1, 0, h - start)
        alpha *= ramp[:, None]
    out = np.dstack([a, alpha * 255]).astype(np.uint8)
    img = Image.fromarray(out, "RGBA")
    if size: img = img.resize(size, Image.LANCZOS)
    img.save(dst, optimize=True)
    print(dst, img.size)

cut(sys.argv[2] + "/harness-cut-source.png", sys.argv[1] + "/harness-cut.png", (320, 0, 960, 720))
cut(sys.argv[2] + "/lanyard-conduit-source.png", sys.argv[1] + "/lanyard-conduit.png", (440, 0, 840, 720), fade_bottom=0.25)
