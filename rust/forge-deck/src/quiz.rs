//! Quiz grading: the graded quizzes of `assessments.Quiz` (mcq, multi-select, true/false,
//! ordering, matching, fill-in).
//!
//! The server used to grade with a Python port (apps/assessments/grading.py) and the
//! apps carried a TypeScript copy (libs/shared quiz-grading.ts), and the two had drifted
//! on rounding. Now one grader lives here: the server calls it through `forge-deck-py`,
//! and the apps can call it through `forge-deck-wasm` (for an editor preview, or to grade
//! on the device when a quiz is taken offline). The cases in
//! `tests/fixtures/quiz-grading.json` are run by cargo, pytest and the TypeScript spec.
//!
//! - [`grade_quiz`] scores a learner's responses against the questions and a pass
//!   threshold, and says which questions were right.
//! - [`quiz_answer_correct`] is the per-question rule, for knowledge checks answered one
//!   question at a time.
//!
//! Scores round like the server always has: halves up, computed exactly in integers
//! (23 of 40 points is 58%).

use std::collections::{BTreeSet, HashMap};

use serde::{Deserialize, Serialize};

use crate::DeckError;

/// The question types, as `type` names them (QUESTION_TYPES in libs/shared constants.ts).
pub const QUESTION_TYPES: [&str; 6] = [
    "mcq",
    "multi_select",
    "true_false",
    "ordering",
    "matching",
    "fill_in",
];

/// The largest set of questions this grades, as JSON text.
pub const MAX_QUIZ_BYTES: usize = 2 * 1024 * 1024;
/// The largest set of responses this grades, as JSON text. Above the API's request size
/// cap (Django's 2.5 MB, re-encoded), so a request the API accepted is never refused here.
pub const MAX_QUIZ_RESPONSE_BYTES: usize = 8 * 1024 * 1024;
/// More questions than this is not a quiz a person takes.
pub const MAX_QUIZ_QUESTIONS: usize = 500;
/// The longest question or option id (`max_length` in the API's serializers).
pub const MAX_QUIZ_ID_CHARS: usize = 100;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum QuestionType {
    Mcq,
    MultiSelect,
    TrueFalse,
    Ordering,
    Matching,
    FillIn,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct QuizOption {
    pub id: String,
    #[serde(default)]
    pub is_correct: bool,
}

/// A question as the grader needs it. Other fields (prompt, option text, feedback) are
/// ignored.
#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct QuizQuestion {
    pub id: String,
    #[serde(rename = "type")]
    pub kind: QuestionType,
    #[serde(default = "one")]
    pub points: u32,
    #[serde(default)]
    pub options: Vec<QuizOption>,
    /// ordering: option ids in the right order. matching: "left:right" pairs.
    /// fill_in: accepted answers.
    #[serde(default)]
    pub answer_key: Vec<String>,
}

fn one() -> u32 {
    1
}

/// A learner's answer to one question (`QuizResponse`).
#[derive(Debug, Clone, Default, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct QuizResponse {
    pub question_id: String,
    /// mcq / true_false: one id. multi_select: many. matching: "left:right" pairs.
    #[serde(default)]
    pub selected_option_ids: Option<Vec<String>>,
    /// fill_in.
    #[serde(default)]
    pub text: Option<String>,
    /// ordering: option ids in the learner's order.
    #[serde(default)]
    pub order: Option<Vec<String>>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct QuestionMark {
    pub question_id: String,
    pub correct: bool,
    pub awarded_points: u32,
}

/// The grade of a whole attempt. Serializes to the API's attempt fields.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct QuizGrade {
    pub earned_points: u64,
    pub total_points: u64,
    /// 0-100, halves rounded up.
    pub score_pct: u8,
    pub passed: bool,
    pub per_question: Vec<QuestionMark>,
}

fn malformed(why: impl Into<String>) -> DeckError {
    DeckError::Malformed(why.into())
}

/// Read and check a quiz's questions (a JSON array).
pub fn parse_questions(json: &str) -> Result<Vec<QuizQuestion>, DeckError> {
    if json.len() > MAX_QUIZ_BYTES {
        return Err(DeckError::Invalid("The quiz is too large to grade.".into()));
    }
    let questions: Vec<QuizQuestion> = serde_json::from_str(json)
        .map_err(|e| malformed(format!("The quiz's questions are malformed: {e}")))?;
    if questions.len() > MAX_QUIZ_QUESTIONS {
        return Err(DeckError::Invalid(format!(
            "A quiz can have at most {MAX_QUIZ_QUESTIONS} questions."
        )));
    }
    let mut seen = BTreeSet::new();
    for q in &questions {
        if q.id.is_empty() || q.id.chars().count() > MAX_QUIZ_ID_CHARS {
            return Err(DeckError::Invalid(
                "A question has a missing or overlong id.".into(),
            ));
        }
        if !seen.insert(q.id.as_str()) {
            return Err(DeckError::Invalid("Question ids must be unique.".into()));
        }
    }
    Ok(questions)
}

/// Read a learner's responses (a JSON array of [`QuizResponse`]).
pub fn parse_responses(json: &str) -> Result<Vec<QuizResponse>, DeckError> {
    if json.len() > MAX_QUIZ_RESPONSE_BYTES {
        return Err(DeckError::Invalid("Those answers are too large.".into()));
    }
    serde_json::from_str(json).map_err(|e| malformed(format!("The answers are malformed: {e}")))
}

fn norm(s: &str) -> String {
    s.trim().to_lowercase()
}

/// Same items, same counts, any order.
fn same_multiset(a: &[String], b: &[String]) -> bool {
    if a.len() != b.len() {
        return false;
    }
    let mut a: Vec<&str> = a.iter().map(String::as_str).collect();
    let mut b: Vec<&str> = b.iter().map(String::as_str).collect();
    a.sort_unstable();
    b.sort_unstable();
    a == b
}

/// Whether `response` answers `question` correctly. No response is wrong.
pub fn quiz_answer_correct(question: &QuizQuestion, response: Option<&QuizResponse>) -> bool {
    let Some(r) = response else {
        return false;
    };
    let selected = r.selected_option_ids.as_deref().unwrap_or(&[]);
    let right = || -> Vec<String> {
        question
            .options
            .iter()
            .filter(|o| o.is_correct)
            .map(|o| o.id.clone())
            .collect()
    };
    match question.kind {
        QuestionType::Mcq | QuestionType::TrueFalse => {
            selected.len() == 1
                && question
                    .options
                    .iter()
                    .any(|o| o.is_correct && o.id == selected[0])
        }
        QuestionType::MultiSelect => same_multiset(selected, &right()),
        QuestionType::Ordering => {
            r.order.as_deref().unwrap_or(&[]) == question.answer_key.as_slice()
        }
        QuestionType::Matching => same_multiset(selected, &question.answer_key),
        QuestionType::FillIn => match r.text.as_deref() {
            Some(text) if !text.is_empty() => {
                let text = norm(text);
                question.answer_key.iter().any(|a| norm(a) == text)
            }
            _ => false,
        },
    }
}

/// `earned` of `total` as a whole percent, halves up, exactly. 0 when there is nothing to
/// earn.
pub fn quiz_percent(earned: u64, total: u64) -> u8 {
    if total == 0 {
        return 0;
    }
    let earned = earned.min(total);
    // floor(earned * 100 / total + 1/2), in integers.
    ((earned * 200 + total) / (2 * total)) as u8
}

/// Grade a learner's attempt. When a question is answered twice, the last answer counts.
pub fn grade_quiz(
    questions: &[QuizQuestion],
    responses: &[QuizResponse],
    pass_threshold: i64,
) -> QuizGrade {
    let by_id: HashMap<&str, &QuizResponse> = responses
        .iter()
        .map(|r| (r.question_id.as_str(), r))
        .collect();
    let mut earned = 0u64;
    let mut total = 0u64;
    let per_question = questions
        .iter()
        .map(|q| {
            total += u64::from(q.points);
            let correct = quiz_answer_correct(q, by_id.get(q.id.as_str()).copied());
            let awarded = if correct { q.points } else { 0 };
            earned += u64::from(awarded);
            QuestionMark {
                question_id: q.id.clone(),
                correct,
                awarded_points: awarded,
            }
        })
        .collect();
    let score_pct = quiz_percent(earned, total);
    QuizGrade {
        earned_points: earned,
        total_points: total,
        score_pct,
        passed: i64::from(score_pct) >= pass_threshold,
        per_question,
    }
}

/// [`grade_quiz`] with JSON text in and out, for the Python and WebAssembly bindings.
pub fn grade_quiz_json(
    questions: &str,
    responses: &str,
    pass_threshold: i64,
) -> Result<String, DeckError> {
    let questions = parse_questions(questions)?;
    let responses = parse_responses(responses)?;
    serde_json::to_string(&grade_quiz(&questions, &responses, pass_threshold))
        .map_err(|e| malformed(e.to_string()))
}

/// [`quiz_answer_correct`] with JSON text in: one question, one response.
pub fn quiz_answer_correct_json(question: &str, response: &str) -> Result<bool, DeckError> {
    if question.len() > MAX_QUIZ_BYTES {
        return Err(DeckError::Invalid(
            "The question is too large to grade.".into(),
        ));
    }
    let question: QuizQuestion = serde_json::from_str(question)
        .map_err(|e| malformed(format!("The question is malformed: {e}")))?;
    if response.len() > MAX_QUIZ_RESPONSE_BYTES {
        return Err(DeckError::Invalid("That answer is too large.".into()));
    }
    let response: QuizResponse = serde_json::from_str(response)
        .map_err(|e| malformed(format!("The answer is malformed: {e}")))?;
    Ok(quiz_answer_correct(&question, Some(&response)))
}
