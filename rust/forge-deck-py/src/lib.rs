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
    m.add("DEFAULT_VOICE", forge_deck::DEFAULT_VOICE)?;
    m.add("FORMAT_VERSION", forge_deck::FORMAT_VERSION)?;
    m.add("InvalidDeck", m.py().get_type::<InvalidDeck>())?;
    Ok(())
}
