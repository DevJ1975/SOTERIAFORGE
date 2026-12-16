#!/usr/bin/env python3
"""Download the Poly Haven assets the HazCom 3D games use (list in polyhaven.json).

Run from games/forge-unity:   python3 "Tools~/hazcom3d/fetch_polyhaven.py"

Everything lands in Assets/ForgeGames/ThirdParty/PolyHaven/ (git-ignored, so the repo
stays small): models as glTF (imported by Unity's glTFast package, which builds URP
materials from the packed AO/roughness/metal maps), tiling textures as JPG maps and
HDRIs for ambient light. Files already downloaded with the right size are skipped, so
it is safe to re-run. Poly Haven assets are CC0; CREDITS.md lists each with its author.

Only the Python standard library is needed (no pip install).
"""

from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent  # games/forge-unity
OUT = PROJECT / "Assets" / "ForgeGames" / "ThirdParty" / "PolyHaven"
API = "https://api.polyhaven.com"
# Poly Haven asks API users to send a descriptive User-Agent.
HEADERS = {"User-Agent": "SoteriaForge-asset-fetch/1.0"}


def get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def inside(folder: Path, name: str) -> Path:
    """folder/name, refusing any name from the API that would land outside folder
    (an absolute path or "../"): the file names come from the network."""
    dest = (folder / name).resolve()
    if not dest.is_relative_to(folder.resolve()):
        raise SystemExit(f"refusing to write outside {folder}: {name}")
    return dest


def download(url: str, dest: Path, size: int | None) -> int:
    # Only Poly Haven's own download host: the URLs come from its API's answers.
    if urllib.parse.urlsplit(url).netloc != "dl.polyhaven.org" or not url.startswith("https://"):
        raise SystemExit(f"refusing to download from outside dl.polyhaven.org: {url}")
    if dest.is_file() and (size is None or dest.stat().st_size == size):
        return 0
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=300) as r:
        data = r.read()
    dest.write_bytes(data)
    return len(data)


def main() -> int:
    spec = json.loads((HERE / "polyhaven.json").read_text())
    credits = []
    total = 0
    for asset in spec["models"]["ids"]:
        res = spec["models"]["resolution"]
        files = get_json(f"{API}/files/{asset}")
        gltf = files["gltf"][res]["gltf"]
        folder = OUT / "Models" / asset
        total += download(gltf["url"], inside(folder, Path(gltf["url"]).name), gltf["size"])
        for rel, inc in gltf.get("include", {}).items():
            total += download(inc["url"], inside(folder, rel), inc["size"])
        credits.append(("model", asset))
        print(f"model   {asset}")
    for asset in spec["textures"]["ids"]:
        res = spec["textures"]["resolution"]
        files = get_json(f"{API}/files/{asset}")
        folder = OUT / "Textures" / asset
        for kind in ("Diffuse", "nor_gl", "arm"):
            f = files[kind][res]["jpg"]
            total += download(f["url"], inside(folder, Path(f["url"]).name), f["size"])
        credits.append(("texture", asset))
        print(f"texture {asset}")
    for asset in spec["hdris"]["ids"]:
        res = spec["hdris"]["resolution"]
        f = get_json(f"{API}/files/{asset}")["hdri"][res]["hdr"]
        total += download(f["url"], inside(OUT / "HDRIs", Path(f["url"]).name), f["size"])
        credits.append(("hdri", asset))
        print(f"hdri    {asset}")

    lines = ["# Poly Haven assets (CC0)", "", "Downloaded by Tools~/hazcom3d/fetch_polyhaven.py.", ""]
    for kind, asset in credits:
        info = get_json(f"{API}/info/{asset}")
        authors = ", ".join(info.get("authors", {}))
        lines.append(f"- {kind}: [{info.get('name', asset)}](https://polyhaven.com/a/{asset}) by {authors}, CC0")
    (OUT / "CREDITS.md").write_text("\n".join(lines) + "\n")
    print(f"done, {total / 1e6:.1f} MB downloaded into {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
