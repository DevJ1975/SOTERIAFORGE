//! The Forge Immersive apps' copy of the shared rules, as a Swift and Kotlin library (UniFFI).
//!
//! The Mac studio and presenter, the iPhone / iPad app and the Android app call the same
//! code the server runs: lesson parsing and validation, the edit operations (applied on
//! the Mac at once, then by the server for real), beat plans (what the renderer draws),
//! learner copies, practice grading, and the offline sync queue's rules and encryption.
//!
//! Everything crosses the boundary as JSON text or bytes, like the Python and WebAssembly
//! bindings, so Swift decodes with `Codable`, Kotlin with kotlinx.serialization, and the
//! bindings stay alike. Builds: `scripts/build-apple-xcframework.sh` (macOS) for Swift;
//! the Android Gradle build (`android/forgekit/core`) for Kotlin.

uniffi::setup_scaffolding!("forge_core");

/// Errors carry a message that is safe to show an author.
///
/// `flat_error`: the apps get the variant plus its message text (from `Display`) rather
/// than a record with a `message` field. A field called `message` clashes with Kotlin's
/// `Throwable.message`, so the Android bindings would not compile; flat errors read the
/// same in Swift and Kotlin.
#[derive(Debug, uniffi::Error)]
#[uniffi(flat_error)]
pub enum ForgeError {
    /// Not JSON, or not the expected shape.
    Malformed { message: String },
    /// The right shape, but over a limit or inconsistent.
    Invalid { message: String },
}

impl std::fmt::Display for ForgeError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            ForgeError::Malformed { message } | ForgeError::Invalid { message } => {
                f.write_str(message)
            }
        }
    }
}

impl std::error::Error for ForgeError {}

impl From<forge_deck::DeckError> for ForgeError {
    fn from(e: forge_deck::DeckError) -> Self {
        match e {
            forge_deck::DeckError::Malformed(message) => ForgeError::Malformed { message },
            forge_deck::DeckError::Invalid(message) => ForgeError::Invalid { message },
        }
    }
}

fn sync_err(message: String) -> ForgeError {
    ForgeError::Invalid { message }
}

// ---------------------------------------------------------------- lessons

/// The lesson format this build reads and writes.
#[uniffi::export]
pub fn lesson_format_version() -> u32 {
    forge_deck::immersive::IMMERSIVE_FORMAT
}

/// Canonical format 2 JSON of a lesson (a format 1 deck is upgraded).
#[uniffi::export]
pub fn lesson_normalize(lesson: String) -> Result<String, ForgeError> {
    Ok(forge_deck::immersive::normalize_lesson_json(&lesson)?)
}

/// The lesson as a learner's device receives it (no answer keys).
#[uniffi::export]
pub fn lesson_learner(lesson: String) -> Result<String, ForgeError> {
    Ok(forge_deck::immersive::learner_lesson_json(&lesson)?)
}

/// Apply a JSON array of edit ops, all or nothing: `{lesson, changedSceneIds}`.
#[uniffi::export]
pub fn lesson_apply_ops(lesson: String, ops: String) -> Result<String, ForgeError> {
    Ok(forge_deck::immersive::apply_ops_json(&lesson, &ops)?)
}

/// What is on screen at one beat of one scene.
#[uniffi::export]
pub fn lesson_plan(
    lesson: String,
    scene_id: String,
    beat_index: u32,
) -> Result<String, ForgeError> {
    Ok(forge_deck::immersive::plan_json(
        &lesson,
        &scene_id,
        beat_index as usize,
    )?)
}

/// Canonical JSON of a valid scene kit.
#[uniffi::export]
pub fn kit_normalize(kit: String) -> Result<String, ForgeError> {
    Ok(forge_deck::immersive::normalize_kit_json(&kit)?)
}

/// Anchor and camera problems of a lesson against a JSON array of kits.
#[uniffi::export]
pub fn lesson_check_kits(lesson: String, kits: String) -> Result<String, ForgeError> {
    Ok(forge_deck::immersive::check_against_kits_json(
        &lesson, &kits,
    )?)
}

/// Grade a hunt the way the server does. Only the Mac studio's preview holds the key;
/// learners' devices never do, and the server's grade is the one that counts.
#[uniffi::export]
pub fn lesson_grade_hunt(
    lesson: String,
    kit: String,
    beat_id: String,
    taps: String,
) -> Result<String, ForgeError> {
    Ok(forge_deck::immersive::grade_hunt_json(
        &lesson, &kit, &beat_id, &taps,
    )?)
}

/// Grade a practice quiz attempt (questions must include the key).
#[uniffi::export]
pub fn quiz_grade(
    questions: String,
    responses: String,
    pass_threshold: i64,
) -> Result<String, ForgeError> {
    Ok(forge_deck::grade_quiz_json(
        &questions,
        &responses,
        pass_threshold,
    )?)
}

// ---------------------------------------------------------------- offline sync

/// The sync queue item format this build reads and writes.
#[uniffi::export]
pub fn sync_protocol_version() -> u32 {
    forge_sync::PROTOCOL_VERSION
}

/// The queue with, per lesson, only the earliest completion, furthest progress and latest
/// bookmark.
#[uniffi::export]
pub fn sync_compact(items: String) -> Result<String, ForgeError> {
    forge_sync::compact_json(&items).map_err(sync_err)
}

/// Seal one queued item: `key` is 32 bytes from the Keychain, `nonce` 12 fresh bytes.
#[uniffi::export]
pub fn sync_seal(
    key: Vec<u8>,
    nonce: Vec<u8>,
    uid: String,
    plaintext: String,
) -> Result<String, ForgeError> {
    forge_sync::seal(&key, &nonce, &uid, plaintext.as_bytes()).map_err(|e| sync_err(e.to_string()))
}

/// Open an item sealed for this learner with this key.
#[uniffi::export]
pub fn sync_open(key: Vec<u8>, uid: String, envelope: String) -> Result<String, ForgeError> {
    let bytes = forge_sync::open(&key, &uid, &envelope).map_err(|e| sync_err(e.to_string()))?;
    String::from_utf8(bytes).map_err(|_| sync_err("Not UTF-8.".into()))
}

/// Milliseconds to wait before retry number `attempt` (1 = first retry).
#[uniffi::export]
pub fn sync_retry_delay_ms(attempt: u32) -> u64 {
    forge_sync::retry_delay_ms(attempt)
}

#[cfg(test)]
mod tests {
    use super::*;

    const LESSON: &str =
        include_str!("../../forge-deck/tests/fixtures/immersive/forklift-preop.lesson.json");

    #[test]
    fn lessons_round_trip_through_the_binding() {
        let normal = lesson_normalize(LESSON.into()).unwrap();
        let plan = lesson_plan(normal.clone(), "preop".into(), 1).unwrap();
        assert!(plan.contains("\"camera\":\"forks\""));
        let learner = lesson_learner(normal).unwrap();
        assert!(!learner.contains("Hydraulic fluid"));
    }

    #[test]
    fn errors_keep_their_message() {
        let err = lesson_normalize("{}".into()).unwrap_err();
        assert_eq!(err.to_string(), "The lesson has no `format` number.");
        assert!(matches!(err, ForgeError::Malformed { .. }));
    }

    #[test]
    fn sync_seals_and_opens() {
        let key = vec![7u8; 32];
        let env = sync_seal(key.clone(), vec![1u8; 12], "u1".into(), "hello".into()).unwrap();
        assert_eq!(sync_open(key, "u1".into(), env).unwrap(), "hello");
    }
}
