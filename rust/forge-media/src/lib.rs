//! forge-media: upload checks and media processing for Soteria Forge.
//!
//! - [`check_upload`]: what a file really is, from its bytes, and whether it is
//!   accepted. Pictures, videos, audio, PDF, ZIP and plain text pass; HTML, SVG,
//!   scripts and programs never do, whatever they are named.
//! - [`process_image`] and [`avatar`]: decode with size limits, turn upright, shrink,
//!   drop metadata (GPS position and the like), and make thumbnails.
//! - [`video`]: probe, then remux or transcode to an H.264 / AAC MP4 that every
//!   browser plays, and grab a poster frame. The encoding is done by ffmpeg.
//!
//! The Django API calls this through the Python module `forge_media`
//! (`rust/forge-media-py`, used by `backend/apps/assets/media.py`).

mod check;
mod image;
mod sniff;
pub mod video;

pub use check::{check_upload, Rejection, Verdict};
pub use image::{avatar, process_image, ImageOptions, ProcessedImage, Rendition};
pub use sniff::{looks_like_text, sniff, Family, Kind, HEAD_LEN};

use thiserror::Error;

/// Bumped when processing changes in a way that makes earlier outputs differ.
pub const PIPELINE_VERSION: u32 = 1;

/// Why media processing failed. Messages are safe to show staff.
#[derive(Debug, Error)]
pub enum MediaError {
    #[error("The picture could not be read: {0}")]
    Decode(String),
    #[error("The picture could not be saved: {0}")]
    Encode(String),
    #[error("{0} can't be processed.")]
    Unsupported(String),
    #[error("It is too big ({width} x {height} pixels).")]
    TooLarge { width: u32, height: u32 },
    #[error("The video is {} minutes long; the limit is {} minutes. Put longer videos on Vimeo.", duration_ms.div_ceil(60_000), max_ms / 60_000)]
    TooLong { duration_ms: u64, max_ms: u64 },
    #[error("The file has no video picture in it.")]
    NoVideo,
    #[error("The video could not be read: {0}")]
    Probe(String),
    #[error("Video processing failed: {0}")]
    Tool(String),
    #[error("Video processing took longer than {0} seconds and was stopped.")]
    Timeout(u64),
}

impl MediaError {
    /// A stable code for the reason, for callers that keep their own messages.
    pub fn code(&self) -> &'static str {
        match self {
            MediaError::Decode(_) => "decode",
            MediaError::Encode(_) => "encode",
            MediaError::Unsupported(_) => "unsupported",
            MediaError::TooLarge { .. } => "too_large",
            MediaError::TooLong { .. } => "too_long",
            MediaError::NoVideo => "no_video",
            MediaError::Probe(_) => "probe",
            MediaError::Tool(_) => "tool",
            MediaError::Timeout(_) => "timeout",
        }
    }
}
