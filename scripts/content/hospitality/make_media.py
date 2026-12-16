"""Turn the raw ElevenLabs downloads into each hospitality folder's media/.

Why this exists: to keep the credit bill sane, many small pictures (quiz options,
sort cards) were generated several to an image as photo grids, and each deck's
Coach Ray narration was recorded as one long take with a pause between slides.
This script undoes both so every course gets one file per picture and one clip
per slide, which is what the loader and the static tests expect.

Run from anywhere:

    python3 courses/hospitality/make_media.py /mnt/project-files/hospitality

It reads <root>/raw/ and <root>/build/grids.json, writes cut pictures to
<root>/cut/, and copies what each course lists in its `pictures` into that
course's media/ folder. Re-running is safe: it overwrites with the same output.
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[3]
LIBRARY = REPO / "backend/data/library/hospitality"
FOLDERS = ["front_to_back", "housekeeping", "kitchen", "nevada"]
# The HazCom course already has clean, correct GHS pictograms drawn in code.
# Reusing them keeps the symbols identical across courses (and AI is bad at them).
GHS_SOURCE = REPO / "backend/data/library/general-industry/hazcom_right_to_know/media"

# Full-size scene pictures are delivered at 1280x720; grid cells keep their own
# shape but are capped so a quiz option never ships a needlessly big file.
SCENE_SIZE = (1280, 720)
CELL_MAX = 960


def trim_white(img, threshold=235):
    """Shave the near-white gutter the image model leaves around grid cells.

    We walk in from each edge while the whole row/column is near white. A cell
    that is itself mostly white (a towel, a pillowcase) could lose real content
    this way, so we never trim more than 6% of a side.
    """
    gray = img.convert("L")
    w, h = gray.size
    px = gray.load()

    def row_white(y):
        return all(px[x, y] >= threshold for x in range(0, w, 4))

    def col_white(x):
        return all(px[x, y] >= threshold for y in range(0, h, 4))

    limit_y, limit_x = int(h * 0.06), int(w * 0.06)
    top = 0
    while top < limit_y and row_white(top):
        top += 1
    bottom = h - 1
    while h - 1 - bottom < limit_y and row_white(bottom):
        bottom -= 1
    left = 0
    while left < limit_x and col_white(left):
        left += 1
    right = w - 1
    while w - 1 - right < limit_x and col_white(right):
        right -= 1
    # A couple of extra pixels removes the anti-aliased edge of the gutter.
    return img.crop((left + 2, top + 2, right - 1, bottom - 1))


def find_gutter(gray, nominal, length, axis):
    """Find the white gutter nearest a nominal grid line.

    The image model doesn't put the gaps exactly at the halves or thirds, so a
    plain split leaves slivers of the neighbouring photo on the edge of a cell.
    We look within 12% of the nominal line for the brightest run of rows (or
    columns) and cut in its middle. With no white gutter, the nominal line wins.
    """
    px = gray.load()
    w, h = gray.size
    span = int(length * 0.12)

    def brightness(i):
        if axis == "row":
            vals = [px[x, i] for x in range(0, w, 6)]
        else:
            vals = [px[i, y] for y in range(0, h, 6)]
        return sum(v >= 235 for v in vals) / len(vals)

    lo, hi = max(1, nominal - span), min(length - 2, nominal + span)
    white = [i for i in range(lo, hi) if brightness(i) > 0.97]
    if not white:
        return nominal
    # Group consecutive white lines into runs and take the run closest to nominal.
    runs, run = [], [white[0]]
    for i in white[1:]:
        if i == run[-1] + 1:
            run.append(i)
        else:
            runs.append(run)
            run = [i]
    runs.append(run)
    best = min(runs, key=lambda r: abs((r[0] + r[-1]) / 2 - nominal))
    return (best[0] + best[-1]) // 2


def cut_grid(path, keys, out):
    """Split a 3x2 (six keys) or 2x2 (four keys) grid image in reading order."""
    img = Image.open(path).convert("RGB")
    gray = img.convert("L")
    cols = 3 if len(keys) == 6 else 2
    rows = 2
    w, h = img.size
    xs = [0] + [find_gutter(gray, c * w // cols, w, "col") for c in range(1, cols)] + [w]
    ys = [0] + [find_gutter(gray, r * h // rows, h, "row") for r in range(1, rows)] + [h]
    for i, key in enumerate(keys):
        r, c = divmod(i, cols)
        cell = trim_white(img.crop((xs[c], ys[r], xs[c + 1], ys[r + 1])))
        cell.thumbnail((CELL_MAX, CELL_MAX))
        cell.save(out / f"{key}.jpg", quality=88)


def save_scene(path, out):
    img = Image.open(path).convert("RGB")
    if img.size != SCENE_SIZE:
        img = img.resize(SCENE_SIZE, Image.LANCZOS)
    img.save(out / f"{path.stem}.jpg", quality=88)


def draw_label_corr(out):
    """A cleaner concentrate label drawn in code, so the pictogram and signal word
    are exactly right (image models garble both)."""
    W, H = 1280, 720
    img = Image.new("RGB", (W, H), (226, 232, 238))
    d = ImageDraw.Draw(img)
    # The label itself: a white card with a thin border, like a jug label.
    d.rounded_rectangle((180, 70, 1100, 650), radius=24, fill="white", outline=(60, 60, 60), width=4)
    try:
        big = ImageFont.truetype("DejaVuSans-Bold.ttf", 110)
        mid = ImageFont.truetype("DejaVuSans-Bold.ttf", 44)
        small = ImageFont.truetype("DejaVuSans.ttf", 30)
    except OSError:
        big = mid = small = ImageFont.load_default()
    d.text((240, 110), "DANGER", font=big, fill=(200, 16, 46))
    d.text((240, 230), "Bathroom Cleaner", font=mid, fill=(20, 20, 20))
    d.text((240, 282), "Concentrate", font=mid, fill=(20, 20, 20))
    lines = [
        "Causes severe skin burns and eye damage.",
        "Wear gloves and eye protection.",
        "Do not mix with bleach or other cleaners.",
        "Dilute before use.",
    ]
    for i, line in enumerate(lines):
        d.text((240, 380 + i * 48), line, font=small, fill=(40, 40, 40))
    picto = Image.open(GHS_SOURCE / "ghs_corr.jpg").convert("RGB")
    picto.thumbnail((280, 280))
    img.paste(picto, (1100 - 40 - picto.width, 100))
    img.save(out / "label_corr.jpg", quality=90)


def split_audio(raw, course_json, media):
    """Cut each deck's single narration take at its pauses, one clip per slide.

    The scripts were joined with a long pause, so silencedetect finds exactly
    (slides - 1) gaps. If the count ever differs we stop rather than guess,
    because a clip on the wrong slide is worse than no clip.
    """
    course = json.loads(course_json.read_text())
    for deck_id, slides in course["decks"].items():
        src = raw / f"AUDIO_{deck_id}.mp3"
        if not src.exists():
            raise SystemExit(f"missing narration take {src}")
        log = subprocess.run(
            ["ffmpeg", "-hide_banner", "-i", str(src), "-af", "silencedetect=noise=-40dB:d=0.9", "-f", "null", "-"],
            capture_output=True, text=True,
        ).stderr
        starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", log)]
        ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
        # Drop a trailing silence that runs to the end of the file (no end, or
        # nothing after it); it is not a gap between two slides.
        gaps = [(s, e) for s, e in zip(starts, ends)]
        hh, mm, ss = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log).groups()
        duration = int(hh) * 3600 + int(mm) * 60 + float(ss)
        gaps = [g for g in gaps if g[0] > 0.3 and g[1] < duration - 0.3]
        if len(gaps) != len(slides) - 1:
            raise SystemExit(f"{deck_id}: {len(gaps)} pauses for {len(slides)} slides")
        # Cut in the middle of each pause, keeping a little breath on both sides.
        cuts = [0.0] + [(s + e) / 2 for s, e in gaps] + [None]
        for i, slide in enumerate(slides):
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-ss", f"{cuts[i]:.3f}"]
            if cuts[i + 1] is not None:
                cmd += ["-to", f"{cuts[i + 1]:.3f}"]
            # Re-encode (not stream copy) so cuts land exactly, then trim the
            # leading/trailing silence so slides don't start with dead air.
            cmd += ["-af", "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                    "silenceremove=start_periods=1:start_threshold=-45dB,areverse,apad=pad_dur=0.4",
                    "-ac", "1", "-b:a", "96k", str(media / f"{slide['id']}.mp3")]
            subprocess.run(cmd, check=True)
        # A slide re-recorded after review lives in raw/SLIDE_<id>.mp3 and replaces its
        # cut from the deck take (cheaper than re-recording the whole deck).
        for slide in slides:
            fix = raw / f"SLIDE_{slide['id']}.mp3"
            if fix.exists():
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(fix), "-af",
                                "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                                "silenceremove=start_periods=1:start_threshold=-45dB,areverse,apad=pad_dur=0.4",
                                "-ac", "1", "-b:a", "96k", str(media / f"{slide['id']}.mp3")], check=True)


def main(root):
    root = Path(root)
    raw, cut = root / "raw", root / "cut"
    cut.mkdir(exist_ok=True)
    grids = json.loads((root / "build/grids.json").read_text())
    for name, keys in grids.items():
        src = raw / f"{name}.png"
        if src.exists():
            cut_grid(src, keys, cut)
        else:
            print("grid not downloaded yet:", name)
    for png in raw.glob("*.png"):
        if png.stem not in grids:
            save_scene(png, cut)
    for ghs in ("ghs_corr", "ghs_excl", "ghs_flame", "ghs_gas"):
        shutil.copy(GHS_SOURCE / f"{ghs}.jpg", cut / f"{ghs}.jpg")
    draw_label_corr(cut)

    missing = []
    for folder in FOLDERS:
        course_dir = LIBRARY / folder
        media = course_dir / "media"
        media.mkdir(exist_ok=True)
        course = json.loads((course_dir / "course.json").read_text())
        for key, pic in course["pictures"].items():
            src = cut / pic["file"]
            if src.exists():
                shutil.copy(src, media / pic["file"])
            else:
                missing.append(f"{folder}:{key}")
        split_audio(raw, course_dir / "course.json", media)
    if missing:
        print("MISSING pictures:", " ".join(missing))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/mnt/project-files/hospitality")
