//! Python module `forge_media`: upload checks and media processing for Django.
//!
//! Every function that does real work releases the GIL, so a web worker keeps
//! answering other requests while a picture is shrunk or a video encodes. See
//! `backend/apps/assets/media.py`.

use std::path::PathBuf;
use std::time::Duration;

use forge_media::video::{self, VideoOptions};
use forge_media::{ImageOptions, MediaError, Rendition};
use pyo3::create_exception;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyDict};

create_exception!(
    forge_media,
    Rejected,
    PyValueError,
    "The upload is refused. The message is safe to show the person uploading."
);
create_exception!(
    forge_media,
    MediaFailed,
    PyValueError,
    "Processing failed. The message is safe to show staff."
);

/// Raised with (code, message): callers show their own text for the code; the
/// message (which may quote ffmpeg or a decoder) is for logs.
fn failed(error: MediaError) -> PyErr {
    MediaFailed::new_err((error.code(), error.to_string()))
}

/// check_upload(declared: str, head: bytes) -> dict
///
/// Decide from the first HEAD_LEN bytes whether an upload is accepted. Returns
/// {"contentType", "family", "corrected"}; raises Rejected(code, message).
#[pyfunction]
fn check_upload<'py>(py: Python<'py>, declared: &str, head: &[u8]) -> PyResult<Bound<'py, PyDict>> {
    let verdict = forge_media::check_upload(declared, head)
        .map_err(|r| Rejected::new_err((r.code(), r.to_string())))?;
    let d = PyDict::new(py);
    d.set_item("contentType", verdict.content_type)?;
    d.set_item(
        "family",
        serde_json::to_value(verdict.family)
            .ok()
            .and_then(|v| v.as_str().map(str::to_owned)),
    )?;
    d.set_item("corrected", verdict.corrected)?;
    Ok(d)
}

/// sniff(head: bytes) -> str | None
///
/// The media type the bytes show, or None.
#[pyfunction]
fn sniff(head: &[u8]) -> Option<&'static str> {
    forge_media::sniff(head).map(|k| k.mime)
}

fn rendition<'py>(py: Python<'py>, r: Rendition) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    d.set_item("bytes", PyBytes::new(py, &r.bytes))?;
    d.set_item("contentType", r.mime)?;
    d.set_item("width", r.width)?;
    d.set_item("height", r.height)?;
    Ok(d)
}

/// process_image(data: bytes, max_side=1920, thumb_side=480, quality=82,
///               max_pixels=64_000_000) -> dict
///
/// Turn upright, shrink, re-encode (dropping metadata) and make a thumbnail. Returns
/// {"main": rendition | None, "thumb": rendition, "width", "height"}, where a rendition
/// is {"bytes", "contentType", "width", "height"}; "main" is None when the upload
/// should be kept as it is (animated GIFs). Raises MediaFailed.
#[pyfunction]
#[pyo3(signature = (data, max_side = 1920, thumb_side = 480, quality = 82, max_pixels = 64_000_000))]
fn process_image<'py>(
    py: Python<'py>,
    data: &[u8],
    max_side: u32,
    thumb_side: u32,
    quality: u8,
    max_pixels: u64,
) -> PyResult<Bound<'py, PyDict>> {
    let opts = ImageOptions {
        max_side,
        thumb_side,
        quality,
        max_pixels,
    };
    let done = py
        .detach(|| forge_media::process_image(data, &opts))
        .map_err(failed)?;
    let d = PyDict::new(py);
    match done.main {
        Some(main) => d.set_item("main", rendition(py, main)?)?,
        None => d.set_item("main", py.None())?,
    }
    d.set_item("thumb", rendition(py, done.thumb)?)?;
    d.set_item("width", done.width)?;
    d.set_item("height", done.height)?;
    Ok(d)
}

/// avatar(data: bytes, side=512, max_pixels=40_000_000) -> dict
///
/// A square, upright, centre-cropped JPEG profile photo with no metadata.
#[pyfunction]
#[pyo3(signature = (data, side = 512, max_pixels = 40_000_000))]
fn avatar<'py>(
    py: Python<'py>,
    data: &[u8],
    side: u32,
    max_pixels: u64,
) -> PyResult<Bound<'py, PyDict>> {
    let r = py
        .detach(|| forge_media::avatar(data, side, max_pixels))
        .map_err(failed)?;
    rendition(py, r)
}

#[allow(clippy::too_many_arguments)]
fn video_options(
    ffmpeg: &str,
    ffprobe: &str,
    max_width: u32,
    max_height: u32,
    crf: u8,
    preset: &str,
    max_duration_s: u64,
    timeout_s: u64,
    threads: u32,
) -> VideoOptions {
    VideoOptions {
        ffmpeg: PathBuf::from(ffmpeg),
        ffprobe: PathBuf::from(ffprobe),
        max_width,
        max_height,
        crf,
        preset: preset.to_owned(),
        max_duration_ms: max_duration_s * 1000,
        timeout: Duration::from_secs(timeout_s),
        threads,
        ..VideoOptions::default()
    }
}

/// transcode_video(src: str, dst: str, mime: str, *, ffmpeg="ffmpeg", ffprobe="ffprobe",
///                 max_width=1280, max_height=720, crf=23, preset="veryfast",
///                 max_duration_s=900, timeout_s=1800, threads=0) -> str
///
/// Write a web-safe H.264 / AAC MP4 of the video at `src` (sniffed as `mime`) to `dst`.
/// Returns JSON: {"input": info, "plan": {"action": "remux" | "transcode", ...},
/// "output": info}, where info has container, durationMs, videoCodec, pixFmt, width,
/// height, rotation, audioCodec. Raises MediaFailed.
#[pyfunction]
#[pyo3(signature = (src, dst, mime, *, ffmpeg = "ffmpeg", ffprobe = "ffprobe",
    max_width = 1280, max_height = 720, crf = 23, preset = "veryfast",
    max_duration_s = 900, timeout_s = 1800, threads = 0))]
#[allow(clippy::too_many_arguments)]
fn transcode_video(
    py: Python<'_>,
    src: PathBuf,
    dst: PathBuf,
    mime: &str,
    ffmpeg: &str,
    ffprobe: &str,
    max_width: u32,
    max_height: u32,
    crf: u8,
    preset: &str,
    max_duration_s: u64,
    timeout_s: u64,
    threads: u32,
) -> PyResult<String> {
    let opts = video_options(
        ffmpeg,
        ffprobe,
        max_width,
        max_height,
        crf,
        preset,
        max_duration_s,
        timeout_s,
        threads,
    );
    let result = py
        .detach(|| video::transcode(&src, &dst, mime, &opts))
        .map_err(failed)?;
    Ok(serde_json::to_string(&result).expect("serialisable"))
}

/// video_frame(src: str, mime: str, at_ms=1000, *, ffmpeg="ffmpeg") -> bytes
///
/// One frame of the video as PNG bytes (the first frame if the video is shorter).
#[pyfunction]
#[pyo3(signature = (src, mime, at_ms = 1000, *, ffmpeg = "ffmpeg"))]
fn video_frame<'py>(
    py: Python<'py>,
    src: PathBuf,
    mime: &str,
    at_ms: u64,
    ffmpeg: &str,
) -> PyResult<Bound<'py, PyBytes>> {
    let opts = VideoOptions {
        ffmpeg: PathBuf::from(ffmpeg),
        ..VideoOptions::default()
    };
    let png = py
        .detach(|| video::frame_png(&src, mime, at_ms, &opts))
        .map_err(failed)?;
    Ok(PyBytes::new(py, &png))
}

#[pymodule(name = "forge_media")]
fn forge_media_module(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(check_upload, m)?)?;
    m.add_function(wrap_pyfunction!(sniff, m)?)?;
    m.add_function(wrap_pyfunction!(process_image, m)?)?;
    m.add_function(wrap_pyfunction!(avatar, m)?)?;
    m.add_function(wrap_pyfunction!(transcode_video, m)?)?;
    m.add_function(wrap_pyfunction!(video_frame, m)?)?;
    m.add("Rejected", m.py().get_type::<Rejected>())?;
    m.add("MediaFailed", m.py().get_type::<MediaFailed>())?;
    m.add("HEAD_LEN", forge_media::HEAD_LEN)?;
    m.add("PIPELINE_VERSION", forge_media::PIPELINE_VERSION)?;
    m.add("__version__", env!("CARGO_PKG_VERSION"))?;
    Ok(())
}
