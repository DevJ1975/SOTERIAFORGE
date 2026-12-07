//! The sealed form of a queued item on the device.
//!
//! A queued item says what a learner did, so on a shared iPad it must not be readable
//! by the next person, or by anyone who copies the app's storage. The app keeps a
//! random 256-bit key in the iOS Keychain and stores each item as
//! `fs1.<base64url(nonce ‖ AES-256-GCM ciphertext)>`, with the learner's id as
//! associated data, so an item sealed for one learner can't be opened as another's.
//!
//! The caller passes a fresh random 12-byte nonce for every seal (the app uses
//! `crypto.getRandomValues`); this crate never reads randomness itself so it stays
//! deterministic and I/O-free.

use aes_gcm::aead::{Aead, KeyInit, Payload};
use aes_gcm::{Aes256Gcm, Nonce};
use base64::engine::general_purpose::URL_SAFE_NO_PAD;
use base64::Engine;

/// Version tag of the envelope format.
pub const ENVELOPE_PREFIX: &str = "fs1.";

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum EnvelopeError {
    /// The key is not 32 bytes or the nonce not 12.
    BadKey,
    /// Not an `fs1.` envelope, or it was changed, or sealed with another key or learner.
    CannotOpen,
}

impl std::fmt::Display for EnvelopeError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(match self {
            EnvelopeError::BadKey => "The key must be 32 bytes and the nonce 12 bytes.",
            EnvelopeError::CannotOpen => "This queued item can't be opened on this device.",
        })
    }
}

impl std::error::Error for EnvelopeError {}

/// Seal `plaintext` for the learner `uid`.
pub fn seal(
    key: &[u8],
    nonce: &[u8],
    uid: &str,
    plaintext: &[u8],
) -> Result<String, EnvelopeError> {
    if key.len() != 32 || nonce.len() != 12 {
        return Err(EnvelopeError::BadKey);
    }
    let cipher = Aes256Gcm::new_from_slice(key).map_err(|_| EnvelopeError::BadKey)?;
    let sealed = cipher
        .encrypt(
            Nonce::from_slice(nonce),
            Payload {
                msg: plaintext,
                aad: uid.as_bytes(),
            },
        )
        .map_err(|_| EnvelopeError::BadKey)?;
    let mut raw = Vec::with_capacity(12 + sealed.len());
    raw.extend_from_slice(nonce);
    raw.extend_from_slice(&sealed);
    Ok(format!("{ENVELOPE_PREFIX}{}", URL_SAFE_NO_PAD.encode(raw)))
}

/// Open an envelope sealed for the learner `uid`.
pub fn open(key: &[u8], uid: &str, envelope: &str) -> Result<Vec<u8>, EnvelopeError> {
    if key.len() != 32 {
        return Err(EnvelopeError::BadKey);
    }
    let body = envelope
        .strip_prefix(ENVELOPE_PREFIX)
        .ok_or(EnvelopeError::CannotOpen)?;
    let raw = URL_SAFE_NO_PAD
        .decode(body)
        .map_err(|_| EnvelopeError::CannotOpen)?;
    if raw.len() < 12 + 16 {
        return Err(EnvelopeError::CannotOpen);
    }
    let (nonce, sealed) = raw.split_at(12);
    let cipher = Aes256Gcm::new_from_slice(key).map_err(|_| EnvelopeError::BadKey)?;
    cipher
        .decrypt(
            Nonce::from_slice(nonce),
            Payload {
                msg: sealed,
                aad: uid.as_bytes(),
            },
        )
        .map_err(|_| EnvelopeError::CannotOpen)
}
