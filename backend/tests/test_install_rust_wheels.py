"""The Dockerfile's Rust wheel installer refuses anything not pinned in the lock."""

import hashlib
import io

import pytest

import install_rust_wheels as installer


def test_no_lock_installs_nothing(tmp_path, monkeypatch):
    called = []
    monkeypatch.setattr(installer.subprocess, "run", lambda *a, **k: called.append(a))
    assert installer.main(str(tmp_path / "missing.lock")) == 0
    assert called == []


def test_verified_wheels_are_installed_and_bad_hashes_refused(tmp_path, monkeypatch):
    body = b"wheel-bytes"
    good = hashlib.sha256(body).hexdigest()
    urls, runs = [], []

    def fake_urlopen(url, timeout):
        urls.append(url)
        return io.BytesIO(body)

    monkeypatch.setattr(installer.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(installer.subprocess, "run", lambda args, check: runs.append(args))
    lock = tmp_path / "rust-wheels.lock"
    lock.write_text(f"# pinned\ntag rust-wheels-v0.1.0\n{good}  forge_deck-0.1.0.whl\n")
    assert installer.main(str(lock)) == 0
    assert urls == [
        "https://github.com/DevJ1975/SOTERIAFORGE/releases/download/rust-wheels-v0.1.0/forge_deck-0.1.0.whl"
    ]
    assert runs[0][-1].endswith("forge_deck-0.1.0.whl")

    lock.write_text(f"tag rust-wheels-v0.1.0\n{'0' * 64}  forge_deck-0.1.0.whl\n")
    with pytest.raises(SystemExit, match="does not match"):
        installer.main(str(lock))
    lock.write_text(f"tag rust-wheels-v0.1.0\n{good}  ../evil.whl\n")
    with pytest.raises(SystemExit, match="Bad wheel name"):
        installer.main(str(lock))


@pytest.mark.parametrize("module", ["forge_deck", "forge_sim", "forge_sync"])
def test_the_api_image_pins_every_module_without_a_python_fallback(module):
    """Without these wheels some endpoints answer 503 (offline sync has no Python copy at
    all; the course builder and simulator scoring need theirs). The tests that use them
    skip when the module is missing, so a missing pin would only show in production."""
    from pathlib import Path

    lock = (Path(__file__).resolve().parent.parent / "rust-wheels.lock").read_text()
    assert f"  {module}-" in lock
