"""Build the course-folder preview videos (Forklift, Forge Manufacturing, HazCom, Warehouse).

    python3 scripts/folders/build_trailers.py [--hazcom-clips <folder>] [--only forklift]

Each trailer is a short, silent, captioned cut of footage the courses already use, so
the preview never promises anything the folder doesn't teach. Output goes to
backend/data/library/folders/media/<slug>.mp4 plus a <slug>.jpg poster (the still the
card shows before the video plays, and instead of it for people who turn motion off).

Why silent: the folder cards autoplay muted (browsers only allow that), so every point
the clip makes has to be on screen as a caption. Keep captions short and true to the
lesson text; they were checked in the CSP review that came with this change.

Needs ffmpeg, Pillow and the Inter font (Debian/Ubuntu: fonts-inter). The HazCom
eyewash clips are the raw v3 renders (no burned-in step captions); they live in the
project files under hazcom/eyewash-video/v3-clips/, not in the repo, so pass that
folder with --hazcom-clips.
"""

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "backend" / "data" / "library" / "folders" / "media"
GI = ROOT / "backend" / "data" / "library" / "general-industry"
FORKLIFT = ROOT / "backend" / "data" / "forklift_demo" / "media"
SITE = ROOT / "apps" / "storefront" / "public" / "assets" / "site"
WH = ROOT / "backend" / "data" / "library" / "warehouse" / "dock_to_rack" / "media"

W, H, FPS = 1280, 720, 30
FADE = 0.4  # seconds of cross-fade between shots
EMBER = (220, 72, 27)  # --sf-ember, so the caption matches the app's orange
FONT = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"

# Each shot: (source, start second for videos or None for stills, seconds, caption).
# Shot choices, briefly, for whoever edits this next:
#  - Forklift opens on the pre-shift walk-around (the habit we most want copied), shows
#    the simulator with Coach Ray, and ends parked with forks flat on the floor.
#  - Manufacturing uses lesson cover pictures that show the safe state (guards on, locks
#    on, pedestrian at the crosswalk). The storefront's grinding "sparks" loop was left
#    out on purpose: a gloved hand near a turning spindle contradicts Lesson 8.
#  - HazCom opens on the splash (the "why"), then the label, pictograms and SDS, and ends
#    on the correct response: eyelids held open at the eyewash while a coworker calls.
#    The chemical-storage picture was left out: cans on an open shelf are a hunt defect.
#  - Warehouse uses Dock to Rack pictures that show the right call only: green light with
#    the plate flat, eye contact at the crosswalk, the rated rack, the closed pallet gate
#    and a clear exit. Hazard pictures (the creeping trailer, the climbed rack) stay in
#    the course, where the narration explains them. The dock caption describes the
#    green light it sits on, not the "red light" rule, so word and picture agree.
SHOTS = {
    "forklift": [
        (FORKLIFT / "b3.mp4", 0.0, 3.6, "Walk around it before every shift"),
        (FORKLIFT / "a2.mp4", 0.6, 3.0, "Know your truck and its load"),
        (SITE / "product" / "sim-clip.mp4", 0.5, 4.0, "Practice with Coach Ray in the simulator"),
        (FORKLIFT / "c4.mp4", 0.0, 3.4, "Stop, look, then move"),
        (FORKLIFT / "c5.mp4", 1.0, 3.4, "When you park: forks flat on the floor"),
    ],
    "forge-manufacturing": [
        (GI / "osha" / "media" / "cover.jpg", None, 2.8, "14 lessons for the plant floor"),
        (GI / "walking_surfaces" / "media" / "cover.jpg", None, 2.4, "Falls and walking surfaces"),
        (GI / "exit_fire" / "media" / "cover.jpg", None, 2.4, "Exit routes and fire"),
        (GI / "loto" / "media" / "cover.jpg", None, 2.4, "Lockout/tagout"),
        (GI / "machine_guarding" / "media" / "cover.jpg", None, 2.4, "Machine guarding"),
        (GI / "pit" / "media" / "cover.jpg", None, 2.4, "Forklifts and pedestrians"),
        (GI / "confined_spaces" / "media" / "cover.jpg", None, 2.8, "Confined spaces"),
    ],
    "hazcom": [
        ("{clips}/v1b.mp4", 0.2, 3.4, "One splash. No goggles."),
        (
            GI / "hazcom_right_to_know" / "media" / "label_shipped.jpg",
            None,
            2.6,
            "Read the label before you pour",
        ),
        (
            GI / "hazcom_right_to_know" / "media" / "ghs_pictograms.jpg",
            None,
            2.6,
            "Know what each pictogram warns about",
        ),
        (
            GI / "hazcom_right_to_know" / "media" / "sds_station_signed.jpg",
            None,
            2.6,
            "Find the safety data sheet fast",
        ),
        ("{clips}/v3.mp4", 3.0, 4.4, "Chemical in your eyes: flush 15 minutes"),
    ],
    "warehouse-safety": [
        (WH / "story_huddle.jpg", None, 2.8, "One peak week, dock to rack"),
        (WH / "restraint_light.jpg", None, 2.6, "Locked to the dock before anyone goes in"),
        (GI / "pit" / "media" / "eye_contact.jpg", None, 2.6, "Eye contact before you cross"),
        (GI / "materials_handling" / "media" / "rack_label.jpg", None, 2.6, "Know the rack's rated load"),
        (WH / "mezz_gate.jpg", None, 2.6, "One side of the gate always closed"),
        (GI / "exit_fire" / "media" / "exit_sign.jpg", None, 2.8, "Exits clear, all the way out"),
    ],
}
# The poster is a frame of this shot, so the still matches what the video opens with.
POSTER_SHOT = {"forklift": 0, "forge-manufacturing": 3, "hazcom": 4, "warehouse-safety": 1}


def run(*args: str) -> None:
    # Our own fixed ffmpeg arguments on files in this repo, run by a person on their machine.
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)  # noqa: S603, S607


def caption_png(text: str, path: Path) -> None:
    """A transparent 1280x720 overlay: a dark pill bottom-left with an ember edge."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, 40)
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    pad_x, pad_y, x, y = 28, 18, 48, H - 72 - (bottom - top) - 2 * 18
    box = (x, y, x + (right - left) + 2 * pad_x + 10, y + (bottom - top) + 2 * pad_y)
    draw.rounded_rectangle(box, radius=14, fill=(17, 20, 26, 215))
    draw.rounded_rectangle((box[0], box[1], box[0] + 10, box[3]), radius=5, fill=EMBER)
    draw.text((x + pad_x + 10 - left, y + pad_y - top), text, font=font, fill="white")
    img.save(path)


def shot(src: Path, start: float | None, seconds: float, caption: Path, out: Path) -> None:
    """One shot at 1280x720/30 fps with its caption burned in. Stills get a slow push-in
    (a gentle Ken Burns zoom) so the trailer never sits on a frozen frame."""
    fit = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
    if start is None:
        frames = round(seconds * FPS)
        # zoompan wobbles on small pictures, so work on a 2x upscale and scale back down.
        video = ["-framerate", f"{FPS}", "-loop", "1", "-t", f"{seconds}", "-i", str(src)]
        chain = (
            f"{fit},scale={W * 2}:{H * 2},"
            f"zoompan=z='1+0.06*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d=1:s={W}x{H}:fps={FPS}"
        )
    else:
        video = ["-ss", f"{start}", "-t", f"{seconds}", "-i", str(src)]
        chain = f"{fit},fps={FPS}"
    run(
        *video,
        "-i", str(caption),
        "-filter_complex", f"[0:v]{chain},format=yuv420p[v];[v][1:v]overlay=0:0,format=yuv420p",
        "-t", f"{seconds}", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        str(out),
    )  # fmt: skip


def join(parts: list[Path], lengths: list[float], out: Path) -> None:
    """Cross-fade the shots into one silent web video (H.264, fast start for streaming)."""
    inputs = [arg for p in parts for arg in ("-i", str(p))]
    chain, last, offset = [], "[0:v]", 0.0
    for i in range(1, len(parts)):
        offset += lengths[i - 1] - FADE
        label = f"[x{i}]"
        chain.append(
            f"{last}[{i}:v]xfade=transition=fade:duration={FADE}:offset={offset:.3f}{label}"
        )
        last = label
    run(
        *inputs,
        "-filter_complex", ";".join(chain),
        "-map", last, "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "30",
        "-profile:v", "high", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(out),
    )  # fmt: skip


def build(slug: str, clips: Path) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        parts, lengths = [], []
        for i, (src, start, seconds, text) in enumerate(SHOTS[slug]):
            src = Path(str(src).format(clips=clips))
            if not src.is_file():
                raise SystemExit(f"{slug}: missing {src}")
            cap = work / f"cap{i}.png"
            caption_png(text, cap)
            part = work / f"shot{i}.mp4"
            shot(src, start, seconds, cap, part)
            parts.append(part)
            lengths.append(seconds)
        join(parts, lengths, OUT / f"{slug}.mp4")
        # Poster: the middle of the chosen shot, as a light JPEG.
        poster = parts[POSTER_SHOT[slug]]
        mid = lengths[POSTER_SHOT[slug]] / 2
        run("-ss", f"{mid}", "-i", str(poster), "-frames:v", "1", "-q:v", "5",
            str(OUT / f"{slug}.jpg"))  # fmt: skip
    size = (OUT / f"{slug}.mp4").stat().st_size
    print(f"{slug}: {sum(lengths) - FADE * (len(lengths) - 1):.1f} s, {size / 1e6:.2f} MB")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--hazcom-clips",
        type=Path,
        default=Path("/mnt/project-files/hazcom/eyewash-video/v3-clips"),
    )
    parser.add_argument("--only", choices=sorted(SHOTS), help="Build one trailer")
    args = parser.parse_args()
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg is not installed.")
    for slug in [args.only] if args.only else SHOTS:
        build(slug, args.hazcom_clips)


if __name__ == "__main__":
    main()
