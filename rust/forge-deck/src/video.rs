//! Which video links a deck accepts. Video is never uploaded; it plays from these hosts.

use serde::Serialize;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum VideoHost {
    /// The standard host for course video.
    Vimeo,
    /// Plays, but an unlisted video is visible to anyone with the link.
    Youtube,
}

const VIMEO: &[&str] = &["vimeo.com", "www.vimeo.com", "player.vimeo.com"];
const YOUTUBE: &[&str] = &[
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtu.be",
    "www.youtube-nocookie.com",
    "youtube-nocookie.com",
];

/// The host of an `https://` video link the player can embed, else None.
///
/// Only the scheme and host are judged here; the player builds the embed address
/// itself, so nothing else in the link reaches the page.
pub fn video_host(url: &str) -> Option<VideoHost> {
    let rest = url.strip_prefix("https://")?;
    if url.len() > 2048 || url.chars().any(|c| c.is_whitespace() || c.is_control()) {
        return None;
    }
    let authority = rest.split(['/', '?', '#']).next()?;
    // No user info or port: "vimeo.com@evil.example" and "vimeo.com:8443" are refused.
    if authority.contains('@') || authority.contains(':') {
        return None;
    }
    let host = authority.to_ascii_lowercase();
    if VIMEO.contains(&host.as_str()) {
        Some(VideoHost::Vimeo)
    } else if YOUTUBE.contains(&host.as_str()) {
        Some(VideoHost::Youtube)
    } else {
        None
    }
}
