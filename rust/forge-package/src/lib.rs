//! Safe reading of uploaded SCORM course packages.
//!
//! A package is a ZIP a tenant uploads; nothing in it is trusted. This crate opens it
//! with hard limits (size, entry count, expanded size, compression ratio, and a time
//! budget), refuses unsafe or encoded paths, encrypted entries and symbolic links,
//! never inflates an entry past the size its header declares, and reads
//! `imsmanifest.xml` with a parser that expands no entities and loads nothing from
//! outside. It then applies the import rules of `backend/apps/standards/packages.py`:
//! SCORM 1.2 or single-SCO SCORM 2004, one organization item pointing at the one SCO,
//! no sequencing, no dependencies, and a local launch file that exists.
//!
//! Messages match the Python importer word for word, so either can run and the
//! person uploading sees the same reason.

mod archive;
mod manifest;
mod path;

use std::time::Duration;

pub use archive::{extract_to, inspect, Package};
pub use manifest::Version;
pub use path::safe_path;

/// The largest upload accepted, in bytes.
pub const MAX_ZIP: u64 = 50_000_000;
/// The largest total of the declared uncompressed sizes.
pub const MAX_EXPANDED: u64 = 200_000_000;
/// The largest single file.
pub const MAX_FILE: u64 = 25_000_000;
/// The most ZIP entries (folders included).
pub const MAX_FILES: usize = 2000;
/// The largest manifest.
pub const MAX_MANIFEST: u64 = 1_000_000;
/// No entry may expand to more than this many times its compressed size.
pub const MAX_RATIO: u64 = 200;
/// The most XML nodes the manifest parser builds.
pub const MAX_XML_NODES: u32 = 200_000;
/// The default time budget for opening and extracting one package.
pub const DEFAULT_TIME_LIMIT: Duration = Duration::from_secs(30);

/// Why a package is refused. `Display` is safe to show the person uploading.
#[derive(Debug, thiserror::Error, PartialEq, Eq)]
pub enum PackageError {
    #[error("Invalid ZIP or unsafe XML manifest.")]
    InvalidZip,
    #[error("Package exceeds 50 MB.")]
    TooLarge,
    #[error("Package exceeds 2,000 entries.")]
    TooManyEntries,
    #[error("Package exceeds 200 MB expanded.")]
    TooLargeExpanded,
    #[error("Package contains an unsafe or encoded path.")]
    UnsafePath,
    #[error("Encrypted files and symbolic links are unsupported.")]
    EncryptedOrLink,
    #[error("Duplicate names or files over 25 MB are unsupported.")]
    DuplicateOrLargeFile,
    #[error("Package compression ratio exceeds the allowed limit.")]
    CompressionRatio,
    #[error("A file in the package is larger than its ZIP header says.")]
    SizeMismatch,
    #[error("Package uses a compression method that is not supported.")]
    UnsupportedCompression,
    #[error("Supply exactly one imsmanifest.xml of at most 1 MB.")]
    ManifestCount,
    #[error("Manifest xml:base is not supported in this release.")]
    XmlBase,
    #[error("Only SCORM 1.2 and single-SCO SCORM 2004 are supported.")]
    UnsupportedVersion,
    #[error("SCORM 2004 sequencing is not supported in this release.")]
    Sequencing,
    #[error("Only single-SCO packages are supported.")]
    NotSingleSco,
    #[error("Supply one organization item referencing the single SCO.")]
    ItemMismatch,
    #[error("Resource dependencies are not supported in this release.")]
    Dependency,
    #[error("Launch href must be a local path without query or fragment.")]
    LaunchHref,
    #[error("The SCO launch file is missing.")]
    LaunchMissing,
    #[error("Package extraction exceeded 30 seconds.")]
    Timeout,
    #[error("Package has a file and a folder with the same name.")]
    PathConflict,
    #[error("Package files could not be written.")]
    Write,
}

impl PackageError {
    /// A short stable code for logs and callers that word their own message.
    pub fn code(&self) -> &'static str {
        match self {
            Self::InvalidZip => "invalid_zip",
            Self::TooLarge => "too_large",
            Self::TooManyEntries => "too_many_entries",
            Self::TooLargeExpanded => "too_large_expanded",
            Self::UnsafePath => "unsafe_path",
            Self::EncryptedOrLink => "encrypted_or_link",
            Self::DuplicateOrLargeFile => "duplicate_or_large_file",
            Self::CompressionRatio => "compression_ratio",
            Self::SizeMismatch => "size_mismatch",
            Self::UnsupportedCompression => "unsupported_compression",
            Self::ManifestCount => "manifest_count",
            Self::XmlBase => "xml_base",
            Self::UnsupportedVersion => "unsupported_version",
            Self::Sequencing => "sequencing",
            Self::NotSingleSco => "not_single_sco",
            Self::ItemMismatch => "item_mismatch",
            Self::Dependency => "dependency",
            Self::LaunchHref => "launch_href",
            Self::LaunchMissing => "launch_missing",
            Self::Timeout => "timeout",
            Self::PathConflict => "path_conflict",
            Self::Write => "write",
        }
    }
}

/// What the importer stores about a package that passed.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Metadata {
    pub version: Version,
    /// The launch file's path inside the package.
    pub launch: String,
    /// The organization item's title, at most 300 characters, or "SCORM".
    pub title: String,
    /// Every file (folders left out) and its size, in archive order.
    pub files: Vec<(String, u64)>,
    /// SHA-256 of the uploaded bytes, lowercase hex.
    pub sha256: String,
}
