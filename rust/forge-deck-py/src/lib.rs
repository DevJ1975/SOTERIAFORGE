//! Python module `forge_deck`: the server's side of the course builder's deck rules.
//!
//! Django calls `normalize` before storing a deck, so a deck the editor would reject is
//! never saved, and `check` before publishing. See `backend/apps/builder/deck.py`.

use forge_deck::DeckError;
use pyo3::create_exception;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

create_exception!(
    forge_deck,
    InvalidDeck,
    PyValueError,
    "The deck is malformed or breaks a limit. The message is safe to show the author."
);

fn raise(error: DeckError) -> PyErr {
    InvalidDeck::new_err(error.to_string())
}

/// normalize(deck: str) -> str
///
/// Parse and validate the deck (JSON text) and return its canonical JSON. Raises InvalidDeck.
#[pyfunction]
fn normalize(py: Python<'_>, deck: &str) -> PyResult<String> {
    py.detach(|| forge_deck::normalize_json(deck))
        .map_err(raise)
}

/// check(deck: str, context: str = "") -> str
///
/// The publish checklist as a JSON array of issues. `context` is JSON with the lesson's
/// `questionIds`, `unansweredQuestionIds` and the tenant's `gameIds`. Raises InvalidDeck.
#[pyfunction]
#[pyo3(signature = (deck, context = ""))]
fn check(py: Python<'_>, deck: &str, context: &str) -> PyResult<String> {
    py.detach(|| forge_deck::check_json(deck, context))
        .map_err(raise)
}

/// stats(deck: str) -> str
///
/// Slide, word and narration counts and an estimated length, as JSON. Raises InvalidDeck.
#[pyfunction]
fn stats(py: Python<'_>, deck: &str) -> PyResult<String> {
    py.detach(|| forge_deck::stats_json(deck)).map_err(raise)
}

/// learner(deck: str) -> str
///
/// The deck as learners receive it: no right answers, explanations, author notes or
/// hidden slides. Raises InvalidDeck.
#[pyfunction]
fn learner(py: Python<'_>, deck: &str) -> PyResult<String> {
    py.detach(|| forge_deck::learner_json(deck)).map_err(raise)
}

/// grade(deck: str, block_id: str, choice_ids: str) -> str
///
/// Grade an answer (a JSON array of choice ids) to a question on the deck, as JSON:
/// `correct`, `correctChoiceIds`, `explain`, `xp`. Raises InvalidDeck when there is no
/// such question or the answer is not one a learner could give.
#[pyfunction]
fn grade(py: Python<'_>, deck: &str, block_id: &str, choice_ids: &str) -> PyResult<String> {
    py.detach(|| forge_deck::grade_json(deck, block_id, choice_ids))
        .map_err(raise)
}

/// learner_activity(config: str) -> str
///
/// An activity (a `Game.config`) as learners receive it: no right buckets for a sort
/// board, no defect flags for an inspection. Raises InvalidDeck.
#[pyfunction]
fn learner_activity(py: Python<'_>, config: &str) -> PyResult<String> {
    py.detach(|| forge_deck::learner_activity(config))
        .map_err(raise)
}

/// grade_activity(config: str, responses: str) -> str
///
/// Grade a learner's finished run of an activity, as JSON: `kind`, `totalItems`,
/// `correctCount`, `score` (null for flip_reveal), `passMark`, `passed`, `unsafe` and
/// per-item `items`. Raises InvalidDeck when the responses aren't a run a learner could
/// finish.
#[pyfunction]
fn grade_activity(py: Python<'_>, config: &str, responses: &str) -> PyResult<String> {
    py.detach(|| forge_deck::grade_activity_json(config, responses))
        .map_err(raise)
}

/// grade_quiz(questions: str, responses: str, pass_threshold: int) -> str
///
/// Grade a learner's quiz attempt, as JSON: `earnedPoints`, `totalPoints`, `scorePct`,
/// `passed` and `perQuestion` (`questionId`, `correct`, `awardedPoints`). `questions`
/// is the quiz's JSON array, `responses` the learner's. Raises InvalidDeck when either
/// is malformed.
#[pyfunction]
fn grade_quiz(
    py: Python<'_>,
    questions: &str,
    responses: &str,
    pass_threshold: i64,
) -> PyResult<String> {
    py.detach(|| forge_deck::grade_quiz_json(questions, responses, pass_threshold))
        .map_err(raise)
}

/// quiz_answer_correct(question: str, response: str) -> bool
///
/// Whether one response (JSON) answers one question (JSON) correctly, for knowledge
/// checks. Raises InvalidDeck when either is malformed.
#[pyfunction]
fn quiz_answer_correct(py: Python<'_>, question: &str, response: &str) -> PyResult<bool> {
    py.detach(|| forge_deck::quiz_answer_correct_json(question, response))
        .map_err(raise)
}

/// voices() -> str
///
/// The narration voice catalog as a JSON array (id, name, gender, language, lang, style).
#[pyfunction]
fn voices() -> String {
    forge_deck::voices_json()
}

/// lesson_normalize(lesson: str) -> str
///
/// Parse a Forge Immersive lesson (format 2, or a format 1 deck, upgraded) and return its
/// canonical format 2 JSON. Raises InvalidDeck.
#[pyfunction]
fn lesson_normalize(py: Python<'_>, lesson: &str) -> PyResult<String> {
    py.detach(|| forge_deck::immersive::normalize_lesson_json(lesson))
        .map_err(raise)
}

/// lesson_learner(lesson: str) -> str
///
/// The lesson as learners' devices receive it: no hunt targets (nor the elements they
/// point at), sequence order, question answers, notes or hidden scenes. Raises InvalidDeck.
#[pyfunction]
fn lesson_learner(py: Python<'_>, lesson: &str) -> PyResult<String> {
    py.detach(|| forge_deck::immersive::learner_lesson_json(lesson))
        .map_err(raise)
}

/// lesson_apply_ops(lesson: str, ops: str) -> str
///
/// Apply a JSON array of edit ops, all or nothing, as JSON `{lesson, changedSceneIds}`.
/// Raises InvalidDeck naming the op that failed.
#[pyfunction]
fn lesson_apply_ops(py: Python<'_>, lesson: &str, ops: &str) -> PyResult<String> {
    py.detach(|| forge_deck::immersive::apply_ops_json(lesson, ops))
        .map_err(raise)
}

/// lesson_problem(lesson: str) -> str | None
///
/// Why the lesson (JSON text) is invalid, as a message safe to show the author, or None
/// when it is valid. Never raises: the answer is data, not an error.
#[pyfunction]
fn lesson_problem(py: Python<'_>, lesson: &str) -> Option<String> {
    py.detach(|| {
        forge_deck::immersive::normalize_lesson_json(lesson)
            .err()
            .map(|e| e.to_string())
    })
}

/// lesson_try_apply_ops(lesson: str, ops: str) -> tuple[str | None, str | None]
///
/// Like lesson_apply_ops, but answers `(result_json, None)` or `(None, message)` (the
/// message is safe to show the author) instead of raising.
#[pyfunction]
fn lesson_try_apply_ops(
    py: Python<'_>,
    lesson: &str,
    ops: &str,
) -> (Option<String>, Option<String>) {
    py.detach(
        || match forge_deck::immersive::apply_ops_json(lesson, ops) {
            Ok(json) => (Some(json), None),
            Err(e) => (None, Some(e.to_string())),
        },
    )
}

/// lesson_plan(lesson: str, scene_id: str, beat_index: int) -> str
///
/// What is on screen at one beat, as JSON. Raises InvalidDeck.
#[pyfunction]
fn lesson_plan(
    py: Python<'_>,
    lesson: &str,
    scene_id: &str,
    beat_index: usize,
) -> PyResult<String> {
    py.detach(|| forge_deck::immersive::plan_json(lesson, scene_id, beat_index))
        .map_err(raise)
}

/// lesson_grade_hunt(lesson: str, kit: str, beat_id: str, taps: str) -> str
///
/// Grade a hazard hunt from a JSON array of taps `{x, y}` (thousandths of the scene), as
/// JSON `{passed, found, missed, wrongTaps, xp}`. Raises InvalidDeck.
#[pyfunction]
fn lesson_grade_hunt(
    py: Python<'_>,
    lesson: &str,
    kit: &str,
    beat_id: &str,
    taps: &str,
) -> PyResult<String> {
    py.detach(|| forge_deck::immersive::grade_hunt_json(lesson, kit, beat_id, taps))
        .map_err(raise)
}

/// lesson_grade(lesson: str, kits: str, beat_id: str, answer: str) -> str
///
/// Grade a device's answer to a beat's interaction (hunt, sequence, inspect or vote).
/// `kits` is a JSON array of scene kits; `answer` is `{taps|order|opened|optionId}`.
/// Returns JSON `{kind, passed, xp, ...}`. Raises InvalidDeck.
#[pyfunction]
fn lesson_grade(
    py: Python<'_>,
    lesson: &str,
    kits: &str,
    beat_id: &str,
    answer: &str,
) -> PyResult<String> {
    py.detach(|| forge_deck::immersive::grade_answer_json(lesson, kits, beat_id, answer))
        .map_err(raise)
}

/// lesson_check_kits(lesson: str, kits: str) -> str
///
/// Anchor and camera problems against a JSON array of kits, as a JSON array of messages
/// (empty when all resolve). Raises InvalidDeck.
#[pyfunction]
fn lesson_check_kits(py: Python<'_>, lesson: &str, kits: &str) -> PyResult<String> {
    py.detach(|| forge_deck::immersive::check_against_kits_json(lesson, kits))
        .map_err(raise)
}

/// kit_normalize(kit: str) -> str
///
/// Parse and validate a scene kit and return its canonical JSON. Raises InvalidDeck.
#[pyfunction]
fn kit_normalize(py: Python<'_>, kit: &str) -> PyResult<String> {
    py.detach(|| forge_deck::immersive::normalize_kit_json(kit))
        .map_err(raise)
}

// --- Crew games (Forge Immersive phase 7) ---------------------------------------------

use forge_deck::games;

/// game_normalize(spec: str) -> str
///
/// Validate a crew game (Hazard Bingo, Two Safe One Not, Tug-of-War) and return its
/// canonical JSON. Raises InvalidDeck with a message safe to show the author.
#[pyfunction]
fn game_normalize(py: Python<'_>, spec: &str) -> PyResult<String> {
    py.detach(|| games::normalize_game_json(spec))
        .map_err(raise)
}

/// game_problem(spec: str) -> str | None
///
/// Why the game would be refused, or None. A message to show the author (returned as
/// data so it never travels through an exception).
#[pyfunction]
fn game_problem(spec: &str) -> Option<String> {
    games::parse_game(spec).err().map(|e| e.to_string())
}

/// game_rounds(spec: str) -> int
#[pyfunction]
fn game_rounds(spec: &str) -> PyResult<usize> {
    Ok(games::parse_game(spec).map_err(raise)?.rounds())
}

/// game_round(spec: str, index: int, with_key: bool) -> str
///
/// One round as JSON `{index, prompt, options: [{id, text}], correct?, explain?}`.
#[pyfunction]
fn game_round(spec: &str, index: usize, with_key: bool) -> PyResult<String> {
    games::round_view_json(spec, index, with_key).map_err(raise)
}

/// game_is_correct(spec: str, index: int, option: str) -> bool
#[pyfunction]
fn game_is_correct(spec: &str, index: usize, option: &str) -> PyResult<bool> {
    let spec = games::parse_game(spec).map_err(raise)?;
    games::is_correct(&spec, index, option).map_err(raise)
}

/// game_bingo_card(spec: str, seed: int) -> list[str]
#[pyfunction]
fn game_bingo_card(spec: &str, seed: u64) -> PyResult<Vec<String>> {
    let spec = games::parse_game(spec).map_err(raise)?;
    games::bingo_card(&spec, seed).map_err(raise)
}

/// game_bingo_lines(size: int, marked: list[bool]) -> int
#[pyfunction]
fn game_bingo_lines(size: usize, marked: Vec<bool>) -> usize {
    games::bingo_lines(size, &marked)
}

/// game_speed_points(base: int, window_ms: int, elapsed_ms: int) -> int
#[pyfunction]
fn game_speed_points(base: u32, window_ms: u64, elapsed_ms: u64) -> u32 {
    games::speed_points(base, window_ms, elapsed_ms)
}

/// game_tug_position(a_right, a_players, b_right, b_players, pull_to_win) -> int
#[pyfunction]
fn game_tug_position(
    a_right: u32,
    a_players: u32,
    b_right: u32,
    b_players: u32,
    pull_to_win: u32,
) -> i32 {
    games::tug_position(a_right, a_players, b_right, b_players, pull_to_win)
}

#[pymodule(name = "forge_deck")]
fn forge_deck_module(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(normalize, m)?)?;
    m.add_function(wrap_pyfunction!(check, m)?)?;
    m.add_function(wrap_pyfunction!(stats, m)?)?;
    m.add_function(wrap_pyfunction!(voices, m)?)?;
    m.add_function(wrap_pyfunction!(learner, m)?)?;
    m.add_function(wrap_pyfunction!(grade, m)?)?;
    m.add_function(wrap_pyfunction!(learner_activity, m)?)?;
    m.add_function(wrap_pyfunction!(grade_activity, m)?)?;
    m.add_function(wrap_pyfunction!(grade_quiz, m)?)?;
    m.add_function(wrap_pyfunction!(quiz_answer_correct, m)?)?;
    m.add_function(wrap_pyfunction!(lesson_normalize, m)?)?;
    m.add_function(wrap_pyfunction!(lesson_learner, m)?)?;
    m.add_function(wrap_pyfunction!(lesson_apply_ops, m)?)?;
    m.add_function(wrap_pyfunction!(lesson_problem, m)?)?;
    m.add_function(wrap_pyfunction!(lesson_try_apply_ops, m)?)?;
    m.add_function(wrap_pyfunction!(lesson_plan, m)?)?;
    m.add_function(wrap_pyfunction!(lesson_grade_hunt, m)?)?;
    m.add_function(wrap_pyfunction!(lesson_grade, m)?)?;
    m.add_function(wrap_pyfunction!(lesson_check_kits, m)?)?;
    m.add_function(wrap_pyfunction!(kit_normalize, m)?)?;
    m.add_function(wrap_pyfunction!(game_normalize, m)?)?;
    m.add_function(wrap_pyfunction!(game_problem, m)?)?;
    m.add_function(wrap_pyfunction!(game_rounds, m)?)?;
    m.add_function(wrap_pyfunction!(game_round, m)?)?;
    m.add_function(wrap_pyfunction!(game_is_correct, m)?)?;
    m.add_function(wrap_pyfunction!(game_bingo_card, m)?)?;
    m.add_function(wrap_pyfunction!(game_bingo_lines, m)?)?;
    m.add_function(wrap_pyfunction!(game_speed_points, m)?)?;
    m.add_function(wrap_pyfunction!(game_tug_position, m)?)?;
    m.add(
        "LESSON_FORMAT_VERSION",
        forge_deck::immersive::IMMERSIVE_FORMAT,
    )?;
    m.add("DEFAULT_VOICE", forge_deck::DEFAULT_VOICE)?;
    m.add("FORMAT_VERSION", forge_deck::FORMAT_VERSION)?;
    m.add("InvalidDeck", m.py().get_type::<InvalidDeck>())?;
    Ok(())
}
