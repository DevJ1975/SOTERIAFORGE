//! The upload gate: is this file what it claims to be, and is it a kind we accept?

use serde::Serialize;
use thiserror::Error;

use crate::sniff::{looks_like_text, sniff, Family, Kind};

/// Text types accepted when the bytes are plain text. Their real type can't be told
/// from the bytes, so the declared one is kept.
const TEXT_TYPES: [&str; 6] = [
    "text/plain",
    "text/csv",
    "text/markdown",
    "text/vtt",
    "application/json",
    "text/x-markdown",
];

/// Image types a browser shows. HEIC (iPhone photos) is recognised but refused, with a
/// message saying how to fix it, because most browsers can't display it.
const SHOWABLE_IMAGES: [&str; 5] = [
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/webp",
    "image/avif",
];

/// An accepted upload.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Verdict {
    /// The type to store and serve the file as. Taken from the bytes, not the browser.
    pub content_type: String,
    pub family: Family,
    /// True when the browser named a different (but same-family) type, such as a
    /// `.mov` sent as `video/mp4`. The stored type is corrected either way.
    pub corrected: bool,
}

/// Why an upload is refused. The message is written for the person uploading.
#[derive(Debug, Clone, PartialEq, Eq, Error)]
pub enum Rejection {
    #[error("This file can run code in a browser ({0}), so it can't be uploaded.")]
    Active(&'static str),
    #[error("This file's contents don't match its type: it says {declared} but it is {actual}.")]
    Mismatch { declared: String, actual: String },
    #[error(
        "iPhone HEIC photos can't be shown in most browsers. Export it as a JPEG and upload that."
    )]
    Heic,
    #[error("This kind of file isn't accepted. Upload a picture, video, audio, PDF, ZIP or plain text file.")]
    Unknown,
    #[error("The file is empty.")]
    Empty,
}

impl Rejection {
    /// A stable code for the reason, for callers that keep their own messages.
    pub fn code(&self) -> &'static str {
        match self {
            Rejection::Active(_) => "active",
            Rejection::Mismatch { .. } => "mismatch",
            Rejection::Heic => "heic",
            Rejection::Unknown => "unknown",
            Rejection::Empty => "empty",
        }
    }
}

fn family_of_declared(declared: &str) -> Option<Family> {
    let (top, _) = declared.split_once('/')?;
    Some(match top {
        "image" => Family::Image,
        "video" => Family::Video,
        "audio" => Family::Audio,
        _ if declared == "application/pdf" => Family::Document,
        _ if declared.contains("zip") => Family::Archive,
        _ if TEXT_TYPES.contains(&declared) => Family::Text,
        _ => return None,
    })
}

fn base_type(content_type: &str) -> String {
    content_type
        .split(';')
        .next()
        .unwrap_or("")
        .trim()
        .to_ascii_lowercase()
}

/// Decide whether an upload is accepted, from the type the browser declared (may be
/// empty), and `head`: the first [`crate::HEAD_LEN`] bytes of the file (all of it if
/// shorter).
///
/// The bytes decide. A declared type is only trusted for plain text, whose type can't
/// be read from the bytes. A file that could run in a browser is always refused.
pub fn check_upload(declared: &str, head: &[u8]) -> Result<Verdict, Rejection> {
    if head.is_empty() {
        return Err(Rejection::Empty);
    }
    let declared = base_type(declared);
    if declared.contains("svg") || declared.contains("html") || declared.contains("xml") {
        return Err(Rejection::Active("markup"));
    }
    // A declared type outside the accepted families (application/javascript, a
    // Windows program...) is refused even when the bytes look harmless.
    let declared_family = family_of_declared(&declared);
    if declared_family.is_none() && !declared.is_empty() && declared != "application/octet-stream" {
        return Err(Rejection::Unknown);
    }
    match sniff(head) {
        Some(Kind {
            family: Family::Active,
            mime,
        }) => Err(Rejection::Active(if mime == "text/html" {
            "HTML, SVG or script"
        } else {
            "a program"
        })),
        Some(Kind {
            mime: "image/heic", ..
        }) => Err(Rejection::Heic),
        Some(kind) => {
            // `application/octet-stream` or nothing: the bytes alone decide.
            if let Some(f) = declared_family {
                if f != kind.family {
                    return Err(Rejection::Mismatch {
                        declared: declared.clone(),
                        actual: kind.mime.to_string(),
                    });
                }
            }
            if kind.family == Family::Image && !SHOWABLE_IMAGES.contains(&kind.mime) {
                return Err(Rejection::Unknown);
            }
            Ok(Verdict {
                content_type: kind.mime.to_string(),
                family: kind.family,
                corrected: declared_family.is_some() && declared != kind.mime,
            })
        }
        None if looks_like_text(head) => {
            let content_type = if TEXT_TYPES.contains(&declared.as_str()) {
                if declared == "text/x-markdown" {
                    "text/markdown".to_string()
                } else {
                    declared.clone()
                }
            } else if declared.is_empty() || declared == "application/octet-stream" {
                "text/plain".to_string()
            } else {
                // Text that claims to be a picture, a video, a PDF...
                return Err(Rejection::Mismatch {
                    declared,
                    actual: "plain text".to_string(),
                });
            };
            Ok(Verdict {
                corrected: false,
                content_type,
                family: Family::Text,
            })
        }
        None => Err(Rejection::Unknown),
    }
}
