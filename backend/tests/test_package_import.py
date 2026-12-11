"""SCORM package import: the Rust checker (forge_package) and the Python fallback must
agree, package for package, on what passes and on the message for what doesn't."""

import io
import zipfile

import pytest

from apps.standards import packages
from apps.standards.packages import InvalidPackage, extract_isolated

forge_package = pytest.importorskip("forge_package")

MANIFEST = """<?xml version="1.0" encoding="UTF-8"?>
<manifest identifier="m" xmlns="http://www.imsproject.org/xsd/imscp_rootv1p1p2"
  xmlns:adlcp="http://www.adlnet.org/xsd/adlcp_rootv1p2">
<metadata><schema>ADL SCORM</schema><schemaversion>1.2</schemaversion></metadata>
<organizations default="org"><organization identifier="org"><title>Org</title>
<item identifier="item" identifierref="sco"><title> Forklift basics </title></item>
</organization></organizations>
<resources><resource identifier="sco" type="webcontent" adlcp:scormtype="sco" href="index.html">
<file href="index.html"/></resource></resources></manifest>"""


def zipped(files, compression=zipfile.ZIP_DEFLATED):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=compression) as archive:
        for name, body in files.items():
            archive.writestr(name, body)
    return buffer.getvalue()


def package(manifest=MANIFEST, extra=None, **kwargs):
    return zipped(
        {"imsmanifest.xml": manifest, "index.html": "<html>Lesson</html>", **(extra or {})},
        **kwargs,
    )


def swap(old, new):
    return package(MANIFEST.replace(old, new))


def symlinked():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("imsmanifest.xml", MANIFEST)
        link = zipfile.ZipInfo("index.html")
        link.external_attr = 0o120777 << 16
        archive.writestr(link, "/etc/passwd")
    return buffer.getvalue()


def encrypted():
    raw = bytearray(package())
    at = 0
    while (at := raw.find(b"PK\x01\x02", at)) != -1:
        raw[at + 8] |= 1
        at += 4
    return bytes(raw)


CASES = {
    "scorm 1.2": package,
    "stored": lambda: package(compression=zipfile.ZIP_STORED),
    "scorm 2004": lambda: swap(">1.2<", ">2004 4th Edition<"),
    "cam 1.3": lambda: swap(">1.2<", ">CAM 1.3<"),
    "folders and assets": lambda: package(extra={"assets/": "", "assets/app.js": "go()"}),
    "nested manifest": lambda: zipped(
        {"course/imsmanifest.xml": MANIFEST, "course/index.html": "x", "course/a/b.css": "y"}
    ),
    "nested manifest, launch outside": lambda: zipped(
        {"course/imsmanifest.xml": MANIFEST, "index.html": "x"}
    ),
    "upper-case manifest name": lambda: zipped({"IMSMANIFEST.XML": MANIFEST, "index.html": "x"}),
    "untitled": lambda: swap("<title> Forklift basics </title>", ""),
    "blank title": lambda: swap("<title> Forklift basics </title>", "<title>   </title>"),
    "long unicode title": lambda: swap("Forklift basics", "é" * 400),
    "utf-16 manifest": lambda: package(MANIFEST.replace("UTF-8", "UTF-16").encode("utf-16")),
    "latin-1 manifest": lambda: package(
        MANIFEST.replace("UTF-8", "ISO-8859-1").replace("Forklift", "Grün").encode("latin-1")
    ),
    "bare doctype": lambda: swap("<manifest ", "<!DOCTYPE manifest><manifest "),
    "upper-case scormType": lambda: swap('adlcp:scormtype="sco"', 'adlcp:scormType="SCO"'),
    "not a zip": lambda: b"not a zip",
    "empty": lambda: b"",
    "no manifest": lambda: zipped({"index.html": "x"}),
    "two manifests": lambda: package(extra={"other/imsmanifest.xml": MANIFEST}),
    "manifest over 1 MB": lambda: package(
        MANIFEST + " " * 1_000_001, compression=zipfile.ZIP_STORED
    ),
    "2,001 entries": lambda: zipped({f"{i}.txt": "" for i in range(2001)}),
    "compression bomb": lambda: package(extra={"bomb.txt": b"0" * 1_000_000}),
    "symlink": symlinked,
    "encrypted": encrypted,
    "parent path": lambda: package(extra={"../evil": "x"}),
    "absolute path": lambda: package(extra={"/evil": "x"}),
    "backslash path": lambda: package(extra={"folder\\evil": "x"}),
    "encoded path": lambda: package(extra={"%2e%2e/evil": "x"}),
    "empty path part": lambda: package(extra={"a//b": "x"}),
    "drive path": lambda: package(extra={"c:evil": "x"}),
    "external entity": lambda: package(
        "<!DOCTYPE a [<!ENTITY x SYSTEM 'file:///etc/passwd'>]><manifest>&x;</manifest>"
    ),
    "entity expansion": lambda: package(
        "<!DOCTYPE a [<!ENTITY a 'aaaaaaaaaa'><!ENTITY b '&a;&a;&a;&a;'>]><manifest>&b;</manifest>"
    ),
    "broken xml": lambda: package("<manifest>"),
    "xml:base": lambda: swap("<metadata>", '<metadata xml:base="https://evil.test/">'),
    "scorm 1.1": lambda: swap(">1.2<", ">1.1<"),
    "two schema versions": lambda: swap(
        "<metadata>", "<metadata><schemaversion>1.2</schemaversion>"
    ),
    "sequencing": lambda: swap("<metadata>", "<metadata><sequencing/>"),
    "asset, no sco": lambda: swap('scormtype="sco"', 'scormtype="asset"'),
    "item points elsewhere": lambda: swap('identifierref="sco"', 'identifierref="missing"'),
    "two items": lambda: swap(
        "</organization>", '<item identifier="b" identifierref="sco"/></organization>'
    ),
    "dependency": lambda: swap("<file href", '<dependency identifierref="d"/><file href'),
    "remote launch": lambda: swap('href="index.html">', 'href="https://evil.test/sco.html">'),
    "launch with query": lambda: swap('href="index.html">', 'href="index.html?a=1">'),
    "launch with fragment": lambda: swap('href="index.html">', 'href="index.html#top">'),
    "protocol-relative launch": lambda: swap('href="index.html">', 'href="//evil.test/x">'),
    "parent launch": lambda: swap('href="index.html">', 'href="../index.html">'),
    "missing launch": lambda: swap('href="index.html">', 'href="missing.html">'),
    "no href": lambda: swap('href="index.html">', ">"),
}


def outcome(check, raw):
    try:
        return "ok", check(raw)
    except InvalidPackage as error:
        return "refused", str(error)


@pytest.mark.parametrize("name", CASES)
def test_rust_and_python_agree(name):
    raw = CASES[name]()
    python = outcome(packages._inspect_zip_python, raw)
    rust = outcome(packages.inspect_zip, raw)
    assert packages.forge_package is not None
    assert rust == python


def test_good_package_metadata():
    metadata, contents = packages.inspect_zip(package(extra={"assets/app.js": "go()"}))
    assert metadata["version"] == "1.2"
    assert metadata["launch"] == "index.html"
    assert metadata["title"] == "Forklift basics"
    assert list(metadata["files"]) == ["imsmanifest.xml", "index.html", "assets/app.js"]
    assert contents[2] == ("assets/app.js", b"go()")


def test_rust_refuses_more_than_python_on_a_lying_size():
    """Python only finds out from the CRC after inflating; Rust stops at the declared size."""
    raw = bytearray(package(extra={"big.txt": b"x" * 4000}))
    for signature, offset in ((b"PK\x03\x04", 22), (b"PK\x01\x02", 24)):
        at = 0
        while (at := raw.find(signature, at)) != -1:
            field = slice(at + offset, at + offset + 4)
            if raw[field] == (4000).to_bytes(4, "little"):
                raw[field] = (40).to_bytes(4, "little")
            at += 4
    with pytest.raises(InvalidPackage):
        packages.inspect_zip(bytes(raw))


def test_rust_time_limit():
    with pytest.raises(forge_package.Rejected) as caught:
        forge_package.inspect(package(), 0)
    assert caught.value.args == ("timeout", "Package extraction exceeded 30 seconds.")


@pytest.mark.parametrize("use_rust", [True, False], ids=["rust", "python child process"])
def test_extract_isolated(use_rust, monkeypatch):
    if not use_rust:
        monkeypatch.setattr(packages, "forge_package", None)
    raw = package(extra={"a/b/c.txt": "deep"})
    with extract_isolated(raw) as (metadata, directory):
        assert metadata["launch"] == "index.html"
        assert set(metadata["files"]) == {"imsmanifest.xml", "index.html", "a/b/c.txt"}
        assert (directory / "a/b/c.txt").read_bytes() == b"deep"
    assert not directory.exists()
    with (
        pytest.raises(InvalidPackage, match="unsafe"),
        extract_isolated(package(extra={"../evil": "x"})),
    ):
        pass


def test_rust_extract_refuses_file_folder_clash(tmp_path):
    raw = package(extra={"a": "file", "a/b": "inside"})
    with pytest.raises(forge_package.Rejected) as caught:
        forge_package.extract(raw, str(tmp_path))
    assert caught.value.args[0] == "path_conflict"
