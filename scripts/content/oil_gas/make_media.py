"""Turn the raw ElevenLabs downloads into the Offshore Core media/ folder.

To keep the credit bill sane, each deck's Coach Ray narration was recorded as one
take with a "[long pause]" between slides. This script cuts each take back into one
clip per slide, and turns every 16:9 picture into a 1280x720 jpg, which is what the
loader and the static tests expect.

    python3 scripts/content/oil_gas/make_media.py /mnt/project-files/oil-gas

It reads <root>/raw/ (AUDIO_<deck>.mp3 and <picture key>.png) and writes straight into
backend/data/library/oil-gas/offshore_core/media/. Re-running is safe.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[3]
COURSE = REPO / "backend/data/library/oil-gas/offshore_core"
SCENE_SIZE = (1280, 720)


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
    raw = Path(root) / "raw"
    media = COURSE / "media"
    media.mkdir(exist_ok=True)
    course = json.loads((COURSE / "course.json").read_text())
    missing = []
    for key, pic in course["pictures"].items():
        png = raw / f"{key}.png"
        if not png.exists():
            missing.append(key)
            continue
        img = Image.open(png).convert("RGB")
        if img.size != SCENE_SIZE:
            img = img.resize(SCENE_SIZE, Image.LANCZOS)
        img.save(media / pic["file"], quality=86)
    split_audio(raw, COURSE / "course.json", media)
    if missing:
        print("MISSING pictures:", " ".join(missing))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/mnt/project-files/oil-gas")
