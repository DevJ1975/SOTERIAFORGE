//! What a file really is, from its first bytes, whatever its name or the browser says.

use serde::Serialize;

/// How many leading bytes [`sniff`] and [`crate::check_upload`] look at. Pass at least
/// this many when the file is that long.
pub const HEAD_LEN: usize = 4096;

/// The broad kind of a file. An upload's declared type must be of the same family as
/// its bytes.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Family {
    Image,
    Video,
    Audio,
    Document,
    Archive,
    Text,
    /// Something that runs: HTML, SVG, XML with scripts, executables. Never accepted.
    Active,
}

/// A file type recognised from its bytes.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
pub struct Kind {
    /// The canonical media type, such as `image/jpeg`.
    pub mime: &'static str,
    pub family: Family,
}

const fn kind(mime: &'static str, family: Family) -> Option<Kind> {
    Some(Kind { mime, family })
}

/// The file type that `head` (the start of a file) shows, or `None` when the bytes
/// match nothing this module knows. Plain text is recognised separately, by
/// [`looks_like_text`].
pub fn sniff(head: &[u8]) -> Option<Kind> {
    use Family::*;
    let h = head;
    if h.starts_with(&[0xFF, 0xD8, 0xFF]) {
        return kind("image/jpeg", Image);
    }
    if h.starts_with(b"\x89PNG\r\n\x1a\n") {
        return kind("image/png", Image);
    }
    if h.starts_with(b"GIF87a") || h.starts_with(b"GIF89a") {
        return kind("image/gif", Image);
    }
    if h.len() >= 12 && &h[0..4] == b"RIFF" {
        match &h[8..12] {
            b"WEBP" => return kind("image/webp", Image),
            b"WAVE" => return kind("audio/wav", Audio),
            b"AVI " => return kind("video/x-msvideo", Video),
            _ => {}
        }
    }
    if h.len() >= 12 && &h[4..8] == b"ftyp" {
        return ftyp(h);
    }
    if h.starts_with(&[0x1A, 0x45, 0xDF, 0xA3]) {
        // EBML: WebM declares its DocType early; anything else is Matroska.
        let window = &h[..h.len().min(64)];
        if contains(window, b"webm") {
            return kind("video/webm", Video);
        }
        return kind("video/x-matroska", Video);
    }
    if h.starts_with(b"OggS") {
        let window = &h[..h.len().min(64)];
        if contains(window, b"theora") {
            return kind("video/ogg", Video);
        }
        return kind("audio/ogg", Audio);
    }
    if h.starts_with(b"fLaC") {
        return kind("audio/flac", Audio);
    }
    if h.starts_with(b"ID3") || (h.len() >= 2 && h[0] == 0xFF && (h[1] & 0xE6) == 0xE2) {
        // An ID3 tag, or an MPEG audio layer III frame header.
        return kind("audio/mpeg", Audio);
    }
    if h.len() >= 2 && h[0] == 0xFF && (h[1] & 0xF6) == 0xF0 {
        return kind("audio/aac", Audio);
    }
    if h.starts_with(b"%PDF-") {
        return kind("application/pdf", Document);
    }
    if h.starts_with(b"PK\x03\x04") || h.starts_with(b"PK\x05\x06") {
        return kind("application/zip", Archive);
    }
    // Executables. Recognised only so the message can say what they are.
    if h.starts_with(b"MZ")
        || h.starts_with(b"\x7fELF")
        || h.starts_with(&[0xCF, 0xFA, 0xED, 0xFE])
        || h.starts_with(&[0xCE, 0xFA, 0xED, 0xFE])
        || h.starts_with(&[0xCA, 0xFE, 0xBA, 0xBE])
        || h.starts_with(b"#!")
    {
        return kind("application/x-executable", Active);
    }
    if is_active_markup(h) {
        return kind("text/html", Active);
    }
    None
}

fn ftyp(h: &[u8]) -> Option<Kind> {
    use Family::*;
    let brand = &h[8..12];
    // The compatible brands that follow the major brand, within the ftyp box.
    let size = u32::from_be_bytes([h[0], h[1], h[2], h[3]]) as usize;
    let end = size.clamp(16, 256).min(h.len());
    let compatible: Vec<&[u8]> = h[16.min(end)..end].chunks_exact(4).collect();
    let has = |b: &[u8]| brand == b || compatible.contains(&b);
    if has(b"avif") || has(b"avis") {
        return kind("image/avif", Image);
    }
    if brand == b"heic" || brand == b"heix" || brand == b"mif1" || brand == b"msf1" {
        return kind("image/heic", Image);
    }
    if brand == b"M4A " || brand == b"M4B " {
        return kind("audio/mp4", Audio);
    }
    if brand == b"qt  " {
        return kind("video/quicktime", Video);
    }
    if brand.starts_with(b"3g") {
        return kind("video/3gpp", Video);
    }
    // isom, iso2..iso9, mp41, mp42, avc1, M4V, dash, MSNV, and the rest of the family.
    kind("video/mp4", Video)
}

fn contains(haystack: &[u8], needle: &[u8]) -> bool {
    haystack.windows(needle.len()).any(|w| w == needle)
}

/// Markup a browser could run: HTML, SVG, XML and script tags, looked for anywhere in
/// the head (case-insensitive), after an optional UTF-8 byte order mark.
fn is_active_markup(head: &[u8]) -> bool {
    let lower: Vec<u8> = head.iter().map(u8::to_ascii_lowercase).collect();
    const MARKERS: [&[u8]; 9] = [
        b"<!doctype html",
        b"<html",
        b"<svg",
        b"<script",
        b"<?xml",
        b"<iframe",
        b"<object",
        b"<embed",
        b"javascript:",
    ];
    MARKERS.iter().any(|m| contains(&lower, m))
}

/// True when `head` is text a person could have written: valid UTF-8 (a multi-byte
/// character cut at the end is allowed), no NUL or other control bytes besides tab,
/// newline, carriage return and form feed, and nothing [`sniff`] would call active.
pub fn looks_like_text(head: &[u8]) -> bool {
    let body = head.strip_prefix(b"\xEF\xBB\xBF").unwrap_or(head);
    let valid = match std::str::from_utf8(body) {
        Ok(_) => true,
        // A character split by the end of the head is fine; anything else is not text.
        Err(e) => e.error_len().is_none() && body.len() - e.valid_up_to() < 4,
    };
    valid
        && !body
            .iter()
            .any(|&b| b < 0x20 && !matches!(b, b'\t' | b'\n' | b'\r' | 0x0C))
        && !is_active_markup(body)
}
