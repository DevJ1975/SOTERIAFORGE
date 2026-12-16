//! The ZIP side: limits checked from the central directory before anything is
//! inflated, then each entry inflated no further than its declared size.

use std::collections::HashSet;
use std::fs::{self, OpenOptions};
use std::io::{self, Cursor, ErrorKind, Read, Write};
use std::path::Path;
use std::time::{Duration, Instant};

use sha2::{Digest, Sha256};
use zip::{CompressionMethod, ZipArchive};

use crate::path::safe_path;
use crate::{
    manifest, Metadata, PackageError, MAX_EXPANDED, MAX_FILE, MAX_FILES, MAX_MANIFEST, MAX_RATIO,
    MAX_ZIP,
};

const CHUNK: usize = 64 * 1024;
const S_IFMT: u32 = 0o170000;
const S_IFLNK: u32 = 0o120000;

/// A checked package with every file's bytes, in archive order.
#[derive(Debug)]
pub struct Package {
    pub metadata: Metadata,
    pub contents: Vec<(String, Vec<u8>)>,
}

struct Entry {
    index: usize,
    name: String,
    size: u64,
}

struct Scan<'r> {
    archive: ZipArchive<Cursor<&'r [u8]>>,
    entries: Vec<Entry>,
    metadata: Metadata,
    deadline: Instant,
}

impl Scan<'_> {
    /// Inflate entry `e` into `sink`, refusing more bytes than it declared and
    /// stopping at the deadline.
    fn copy(&mut self, e: &Entry, sink: &mut impl Write) -> Result<(), PackageError> {
        let file = self
            .archive
            .by_index(e.index)
            .map_err(|_| PackageError::InvalidZip)?;
        let mut limited = file.take(e.size + 1);
        let mut buf = vec![0u8; CHUNK];
        let mut total = 0u64;
        loop {
            if Instant::now() > self.deadline {
                return Err(PackageError::Timeout);
            }
            let n = match limited.read(&mut buf) {
                Ok(0) => break,
                Ok(n) => n,
                Err(e) if e.kind() == ErrorKind::Interrupted => continue,
                Err(_) => return Err(PackageError::InvalidZip),
            };
            total += n as u64;
            if total > e.size {
                return Err(PackageError::SizeMismatch);
            }
            sink.write_all(&buf[..n]).map_err(|_| PackageError::Write)?;
        }
        if total != e.size {
            return Err(PackageError::SizeMismatch);
        }
        Ok(())
    }
}

fn scan(raw: &[u8], limit: Duration) -> Result<Scan<'_>, PackageError> {
    let deadline = Instant::now() + limit;
    if raw.len() as u64 > MAX_ZIP {
        return Err(PackageError::TooLarge);
    }
    let mut archive = ZipArchive::new(Cursor::new(raw)).map_err(|_| PackageError::InvalidZip)?;
    if archive.len() > MAX_FILES {
        return Err(PackageError::TooManyEntries);
    }

    // Header facts only: by_index_raw inflates nothing and opens encrypted entries.
    struct Header {
        name: String,
        size: u64,
        compressed: u64,
        encrypted: bool,
        link: bool,
        method: CompressionMethod,
    }
    let mut headers = Vec::with_capacity(archive.len());
    for index in 0..archive.len() {
        let f = archive
            .by_index_raw(index)
            .map_err(|_| PackageError::InvalidZip)?;
        headers.push(Header {
            name: f.name().map_err(|_| PackageError::InvalidZip)?.into_owned(),
            size: f.size(),
            compressed: f.compressed_size(),
            encrypted: f.encrypted(),
            link: (f.external_attributes() >> 16) & S_IFMT == S_IFLNK,
            method: f.compression(),
        });
    }
    let expanded = headers
        .iter()
        .fold(0u64, |sum, h| sum.saturating_add(h.size));
    if expanded > MAX_EXPANDED {
        return Err(PackageError::TooLargeExpanded);
    }

    let mut seen = HashSet::new();
    let mut entries = Vec::new();
    for (index, h) in headers.into_iter().enumerate() {
        let name = safe_path(h.name.trim_end_matches('/'))?.to_owned();
        if h.encrypted || h.link {
            return Err(PackageError::EncryptedOrLink);
        }
        if h.name.ends_with('/') {
            continue;
        }
        if !seen.insert(name.clone()) || h.size > MAX_FILE {
            return Err(PackageError::DuplicateOrLargeFile);
        }
        if h.size > h.compressed.max(1).saturating_mul(MAX_RATIO) {
            return Err(PackageError::CompressionRatio);
        }
        if !matches!(
            h.method,
            CompressionMethod::Stored | CompressionMethod::Deflated
        ) {
            return Err(PackageError::UnsupportedCompression);
        }
        entries.push(Entry {
            index,
            name,
            size: h.size,
        });
    }

    let manifests: Vec<usize> = entries
        .iter()
        .enumerate()
        .filter(|(_, e)| {
            let base = e.name.rsplit('/').next().unwrap_or(&e.name);
            base.eq_ignore_ascii_case("imsmanifest.xml")
        })
        .map(|(i, _)| i)
        .collect();
    let [m] = manifests.as_slice() else {
        return Err(PackageError::ManifestCount);
    };
    if entries[*m].size > MAX_MANIFEST {
        return Err(PackageError::ManifestCount);
    }

    let mut scan = Scan {
        archive,
        entries: Vec::new(),
        metadata: Metadata {
            version: manifest::Version::Scorm12,
            launch: String::new(),
            title: String::new(),
            files: entries.iter().map(|e| (e.name.clone(), e.size)).collect(),
            sha256: String::new(),
        },
        deadline,
    };
    let manifest_entry = &entries[*m];
    let mut bytes = Vec::with_capacity(manifest_entry.size as usize);
    scan.copy(manifest_entry, &mut bytes)?;
    let parsed = manifest::read(&bytes)?;

    let launch = match manifest_entry.name.rfind('/') {
        Some(i) => format!("{}/{}", &manifest_entry.name[..i], parsed.href),
        None => parsed.href,
    };
    if !seen.contains(&launch) {
        return Err(PackageError::LaunchMissing);
    }

    scan.metadata.version = parsed.version;
    scan.metadata.launch = launch;
    scan.metadata.title = parsed.title;
    scan.metadata.sha256 = Sha256::digest(raw)
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect();
    scan.entries = entries;
    Ok(scan)
}

/// Check a package and return its metadata and every file's bytes.
///
/// Holds the whole expanded package (up to 200 MB) in memory; the import worker uses
/// [`extract_to`], which streams to disk.
pub fn inspect(raw: &[u8], limit: Duration) -> Result<Package, PackageError> {
    let mut scan = scan(raw, limit)?;
    let entries = std::mem::take(&mut scan.entries);
    let mut contents = Vec::with_capacity(entries.len());
    for e in &entries {
        let mut body = Vec::with_capacity(e.size as usize);
        scan.copy(e, &mut body)?;
        contents.push((e.name.clone(), body));
    }
    Ok(Package {
        metadata: scan.metadata,
        contents,
    })
}

/// Check a package and write its files under `directory`, which must exist and
/// should be new and empty. Never follows or creates links, never overwrites.
pub fn extract_to(raw: &[u8], directory: &Path, limit: Duration) -> Result<Metadata, PackageError> {
    let mut scan = scan(raw, limit)?;
    let entries = std::mem::take(&mut scan.entries);
    for e in &entries {
        let path = directory.join(&e.name);
        if let Some(parent) = path.parent() {
            fs::create_dir_all(parent).map_err(conflict)?;
        }
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&path)
            .map_err(conflict)?;
        scan.copy(e, &mut file)?;
        file.flush().map_err(|_| PackageError::Write)?;
    }
    Ok(scan.metadata)
}

fn conflict(error: io::Error) -> PackageError {
    match error.kind() {
        ErrorKind::AlreadyExists | ErrorKind::NotADirectory | ErrorKind::IsADirectory => {
            PackageError::PathConflict
        }
        _ => PackageError::Write,
    }
}
