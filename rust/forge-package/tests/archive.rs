//! End-to-end: real ZIPs, built here, through `inspect` and `extract_to`.

use std::io::{Cursor, Write};
use std::path::PathBuf;
use std::time::Duration;

use forge_package::{extract_to, inspect, PackageError, Version, DEFAULT_TIME_LIMIT};
use zip::write::SimpleFileOptions;
use zip::{CompressionMethod, ZipWriter};

const MANIFEST: &str = r#"<?xml version="1.0"?>
<manifest identifier="m" xmlns:adlcp="http://www.adlnet.org/xsd/adlcp_rootv1p2">
  <metadata><schemaversion>1.2</schemaversion></metadata>
  <organizations><organization identifier="o">
    <item identifier="i" identifierref="sco"><title>Forklift</title></item>
  </organization></organizations>
  <resources><resource identifier="sco" adlcp:scormtype="sco" href="index.html"/></resources>
</manifest>"#;

fn build(files: &[(&str, &[u8])], method: CompressionMethod) -> Vec<u8> {
    let mut zip = ZipWriter::new(Cursor::new(Vec::new()));
    let options = SimpleFileOptions::default().compression_method(method);
    for (name, body) in files {
        if name.ends_with('/') {
            zip.add_directory(*name, options).unwrap();
        } else {
            zip.start_file(*name, options).unwrap();
            zip.write_all(body).unwrap();
        }
    }
    zip.finish().unwrap().into_inner()
}

fn package(extra: &[(&str, &[u8])]) -> Vec<u8> {
    let mut files: Vec<(&str, &[u8])> = vec![
        ("imsmanifest.xml", MANIFEST.as_bytes()),
        ("index.html", b"<html>Lesson</html>"),
    ];
    files.extend_from_slice(extra);
    build(&files, CompressionMethod::Deflated)
}

fn err(raw: &[u8]) -> PackageError {
    inspect(raw, DEFAULT_TIME_LIMIT).unwrap_err()
}

fn scratch(name: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("forge-package-{name}-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(&dir).unwrap();
    dir
}

#[test]
fn inspects_a_good_package() {
    let raw = package(&[("assets/", b""), ("assets/app.js", b"go()")]);
    let p = inspect(&raw, DEFAULT_TIME_LIMIT).unwrap();
    assert_eq!(p.metadata.version, Version::Scorm12);
    assert_eq!(p.metadata.launch, "index.html");
    assert_eq!(p.metadata.title, "Forklift");
    let names: Vec<&str> = p.metadata.files.iter().map(|(n, _)| n.as_str()).collect();
    assert_eq!(names, ["imsmanifest.xml", "index.html", "assets/app.js"]);
    assert_eq!(
        p.contents[2],
        ("assets/app.js".to_owned(), b"go()".to_vec())
    );
    assert_eq!(p.metadata.sha256.len(), 64);
}

#[test]
fn launch_is_relative_to_a_nested_manifest() {
    let raw = build(
        &[
            ("course/imsmanifest.xml", MANIFEST.as_bytes()),
            ("course/index.html", b"x"),
        ],
        CompressionMethod::Stored,
    );
    assert_eq!(
        inspect(&raw, DEFAULT_TIME_LIMIT).unwrap().metadata.launch,
        "course/index.html"
    );
    let raw = build(
        &[
            ("course/imsmanifest.xml", MANIFEST.as_bytes()),
            ("index.html", b"x"),
        ],
        CompressionMethod::Stored,
    );
    assert_eq!(err(&raw), PackageError::LaunchMissing);
}

#[test]
fn extracts_to_disk() {
    let dir = scratch("extract");
    let raw = package(&[("a/b/c.txt", b"deep")]);
    let m = extract_to(&raw, &dir, DEFAULT_TIME_LIMIT).unwrap();
    assert_eq!(m.files.len(), 3);
    assert_eq!(std::fs::read(dir.join("a/b/c.txt")).unwrap(), b"deep");
    assert_eq!(
        std::fs::read(dir.join("index.html")).unwrap(),
        b"<html>Lesson</html>"
    );
    // A file and a folder of the same name cannot both be written.
    let conflict = scratch("conflict");
    let raw = package(&[("a", b"file"), ("a/b", b"inside")]);
    assert_eq!(
        extract_to(&raw, &conflict, DEFAULT_TIME_LIMIT),
        Err(PackageError::PathConflict)
    );
    std::fs::remove_dir_all(dir).unwrap();
    std::fs::remove_dir_all(conflict).unwrap();
}

#[test]
fn refuses_unsafe_paths() {
    for path in [
        "../evil",
        "/evil",
        "folder\\evil",
        "%2e%2e/evil",
        "a//b",
        "c:x",
    ] {
        assert_eq!(
            err(&package(&[(path, b"bad")])),
            PackageError::UnsafePath,
            "{path}"
        );
    }
}

#[test]
fn refuses_links() {
    let mut zip = ZipWriter::new(Cursor::new(Vec::new()));
    let options = SimpleFileOptions::default();
    zip.start_file("imsmanifest.xml", options).unwrap();
    zip.write_all(MANIFEST.as_bytes()).unwrap();
    zip.add_symlink("index.html", "/etc/passwd", options)
        .unwrap();
    let raw = zip.finish().unwrap().into_inner();
    assert_eq!(err(&raw), PackageError::EncryptedOrLink);
}

#[test]
fn refuses_encrypted_entries() {
    let mut raw = package(&[]);
    // Set the "encrypted" flag on every central directory record.
    let mut i = 0;
    while let Some(at) = raw[i..].windows(4).position(|w| w == b"PK\x01\x02") {
        raw[i + at + 8] |= 1;
        i += at + 4;
    }
    assert_eq!(err(&raw), PackageError::EncryptedOrLink);
}

#[test]
fn refuses_size_limits_and_bombs() {
    assert_eq!(err(&vec![0u8; 50_000_001]), PackageError::TooLarge);
    assert_eq!(err(b"not a zip"), PackageError::InvalidZip);

    let names: Vec<String> = (0..2001).map(|i| format!("{i}.txt")).collect();
    let files: Vec<(&str, &[u8])> = names.iter().map(|n| (n.as_str(), &b""[..])).collect();
    assert_eq!(
        err(&build(&files, CompressionMethod::Stored)),
        PackageError::TooManyEntries
    );

    let zeros = vec![b'0'; 1_000_000];
    assert_eq!(
        err(&package(&[("bomb.txt", &zeros)])),
        PackageError::CompressionRatio
    );
}

/// An entry whose header claims fewer bytes than it inflates to is cut off, not
/// trusted: patch the declared size of `big.txt` down in both headers. Whichever
/// notices first (our byte count or zip's own length/CRC check) refuses it.
#[test]
fn refuses_an_entry_that_lies_about_its_size() {
    let body = vec![b'x'; 4000];
    let mut raw = package(&[("big.txt", &body)]);
    let declared = 4000u32.to_le_bytes();
    let small = 40u32.to_le_bytes();
    for (sig, off) in [(b"PK\x03\x04", 22usize), (b"PK\x01\x02", 24usize)] {
        let mut i = 0;
        while let Some(at) = raw[i..].windows(4).position(|w| w == sig) {
            let p = i + at + off;
            if raw[p..p + 4] == declared {
                raw[p..p + 4].copy_from_slice(&small);
            }
            i += at + 4;
        }
    }
    let e = err(&raw);
    assert!(
        matches!(e, PackageError::SizeMismatch | PackageError::InvalidZip),
        "{e:?}"
    );
}

#[test]
fn stops_at_the_time_limit() {
    let raw = package(&[]);
    assert_eq!(
        inspect(&raw, Duration::ZERO).unwrap_err(),
        PackageError::Timeout
    );
}

#[test]
fn refuses_missing_or_extra_manifests() {
    let raw = build(&[("index.html", b"x")], CompressionMethod::Stored);
    assert_eq!(err(&raw), PackageError::ManifestCount);
    let raw = package(&[("other/IMSMANIFEST.XML", MANIFEST.as_bytes())]);
    assert_eq!(err(&raw), PackageError::ManifestCount);
}
