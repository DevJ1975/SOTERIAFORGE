"""Install the Rust wheels (forge_sim, forge_deck, forge_report, forge_matrix) from the lock.

Run by the Dockerfile. The lock names a GitHub release tag and the SHA-256 of each
wheel; a wheel whose hash doesn't match is refused. With no lock, nothing is
installed and the features that need the wheels answer 503.

rust-wheels.lock format (comments with #):
    tag rust-wheels-v0.1.0
    <sha256>  <wheel file name>
"""

import hashlib
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

REPO = "DevJ1975/SOTERIAFORGE"


def main(lock_path: str) -> int:
    lock = Path(lock_path)
    if not lock.exists():
        print("rust-wheels.lock not found; skipping the Rust wheels.")
        return 0
    tag, wheels = None, []
    for raw in lock.read_text().splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("tag "):
            tag = line.split()[1]
        else:
            digest, name = line.split()
            wheels.append((digest.lower(), name.lstrip("*")))
    if not tag or not wheels:
        print("rust-wheels.lock has no tag or wheels; skipping.")
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for digest, name in wheels:
            if "/" in name or not name.endswith(".whl"):
                raise SystemExit(f"Bad wheel name in lock: {name!r}")
            url = f"https://github.com/{REPO}/releases/download/{tag}/{name}"
            data = urllib.request.urlopen(url, timeout=60).read()  # noqa: S310 (fixed https URL)
            actual = hashlib.sha256(data).hexdigest()
            if actual != digest:
                raise SystemExit(f"{name}: SHA-256 {actual} does not match the lock ({digest})")
            path = Path(tmp) / name
            path.write_bytes(data)
            paths.append(str(path))
            print(f"verified {name}")
        uv = shutil.which("uv") or "/bin/uv"
        # Only verified wheel files from the lock are passed.
        subprocess.run([uv, "pip", "install", "--no-deps", *paths], check=True)  # noqa: S603
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "rust-wheels.lock"))
