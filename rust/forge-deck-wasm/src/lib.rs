//! The course builder editor's copy of the deck rules, compiled to WebAssembly.
//!
//! The editor calls `check` after every change to keep the publish checklist live,
//! with the same code the server runs before it stores or publishes a deck.
//! Errors come back as JS exceptions holding a message safe to show the author.
//!
//! Build: `wasm-pack build rust/forge-deck-wasm --target web` (see rust/README.md).

use wasm_bindgen::prelude::*;

fn js(error: forge_deck::DeckError) -> JsError {
    JsError::new(&error.to_string())
}

/// Canonical JSON of a valid deck; throws on an invalid one.
#[wasm_bindgen]
pub fn normalize(deck: &str) -> Result<String, JsError> {
    forge_deck::normalize_json(deck).map_err(js)
}

/// The publish checklist as a JSON array (`severity`, `code`, `message`, `slideId`, `blockId`).
#[wasm_bindgen]
pub fn check(deck: &str, context: &str) -> Result<String, JsError> {
    forge_deck::check_json(deck, context).map_err(js)
}

/// Counts and estimated length, as JSON.
#[wasm_bindgen]
pub fn stats(deck: &str) -> Result<String, JsError> {
    forge_deck::stats_json(deck).map_err(js)
}

/// The deck format this build reads and writes.
#[wasm_bindgen(js_name = formatVersion)]
pub fn format_version() -> u32 {
    forge_deck::FORMAT_VERSION
}

/// The narration voice catalog as JSON, for the voice picker.
#[wasm_bindgen]
pub fn voices() -> String {
    forge_deck::voices_json()
}

/// The deck as learners receive it (no right answers, notes or hidden slides), as JSON.
#[wasm_bindgen]
pub fn learner(deck: &str) -> Result<String, JsError> {
    forge_deck::learner_json(deck).map_err(js)
}

/// Grade an answer (JSON array of choice ids) to a question, for the editor's preview.
#[wasm_bindgen]
pub fn grade(deck: &str, block_id: &str, choice_ids: &str) -> Result<String, JsError> {
    forge_deck::grade_json(deck, block_id, choice_ids).map_err(js)
}

/// An activity as learners receive it (no answer key for sort boards and inspections).
#[wasm_bindgen(js_name = learnerActivity)]
pub fn learner_activity(config: &str) -> Result<String, JsError> {
    forge_deck::learner_activity(config).map_err(js)
}

/// Grade a finished run of an activity, exactly as the server does, as JSON.
#[wasm_bindgen(js_name = gradeActivity)]
pub fn grade_activity(config: &str, responses: &str) -> Result<String, JsError> {
    forge_deck::grade_activity_json(config, responses).map_err(js)
}

/// Grade a quiz attempt exactly as the server does, as JSON (`earnedPoints`,
/// `totalPoints`, `scorePct`, `passed`, `perQuestion`). `questions` must include the
/// answer key, so call this in the editor, or on a device that was given the key.
#[wasm_bindgen(js_name = gradeQuiz)]
pub fn grade_quiz(
    questions: &str,
    responses: &str,
    pass_threshold: i32,
) -> Result<String, JsError> {
    forge_deck::grade_quiz_json(questions, responses, i64::from(pass_threshold)).map_err(js)
}

/// Whether one response answers one question correctly (a knowledge check).
#[wasm_bindgen(js_name = quizAnswerCorrect)]
pub fn quiz_answer_correct(question: &str, response: &str) -> Result<bool, JsError> {
    forge_deck::quiz_answer_correct_json(question, response).map_err(js)
}

/// The Forge Immersive lesson format this build writes.
#[wasm_bindgen(js_name = lessonFormatVersion)]
pub fn lesson_format_version() -> u32 {
    forge_deck::immersive::IMMERSIVE_FORMAT
}

/// Canonical format 2 JSON of a lesson (a format 1 deck is upgraded); throws if invalid.
#[wasm_bindgen(js_name = lessonNormalize)]
pub fn lesson_normalize(lesson: &str) -> Result<String, JsError> {
    forge_deck::immersive::normalize_lesson_json(lesson).map_err(js)
}

/// Apply a JSON array of edit ops, all or nothing: JSON `{lesson, changedSceneIds}`.
#[wasm_bindgen(js_name = lessonApplyOps)]
pub fn lesson_apply_ops(lesson: &str, ops: &str) -> Result<String, JsError> {
    forge_deck::immersive::apply_ops_json(lesson, ops).map_err(js)
}

/// What is on screen at one beat of one scene, as JSON.
#[wasm_bindgen(js_name = lessonPlan)]
pub fn lesson_plan(lesson: &str, scene_id: &str, beat_index: usize) -> Result<String, JsError> {
    forge_deck::immersive::plan_json(lesson, scene_id, beat_index).map_err(js)
}

/// The lesson as learners receive it, as JSON.
#[wasm_bindgen(js_name = lessonLearner)]
pub fn lesson_learner(lesson: &str) -> Result<String, JsError> {
    forge_deck::immersive::learner_lesson_json(lesson).map_err(js)
}

/// Canonical JSON of a valid scene kit; throws on an invalid one.
#[wasm_bindgen(js_name = kitNormalize)]
pub fn kit_normalize(kit: &str) -> Result<String, JsError> {
    forge_deck::immersive::normalize_kit_json(kit).map_err(js)
}

/// Anchor and camera problems against a JSON array of kits, as a JSON array.
#[wasm_bindgen(js_name = lessonCheckKits)]
pub fn lesson_check_kits(lesson: &str, kits: &str) -> Result<String, JsError> {
    forge_deck::immersive::check_against_kits_json(lesson, kits).map_err(js)
}
