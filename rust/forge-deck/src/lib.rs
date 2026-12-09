//! The slide deck format of the Soteria Forge course builder.
//!
//! One crate decides what a valid deck is, and it runs in three places so they can never
//! disagree: the editor in the browser and the desktop app (WebAssembly, `forge-deck-wasm`)
//! and the Django API (`forge-deck-py`), which refuses to store a deck this crate rejects.
//!
//! - [`parse`] reads untrusted JSON into a [`Deck`] and enforces the hard limits: shape,
//!   sizes, unique ids, allowed video hosts. A deck that fails is never saved.
//! - [`check`] lists what a person should fix before publishing (a picture with no
//!   description, a question with no right answer). Blockers stop a publish; warnings don't.
//! - [`stats`] counts what the deck costs to narrate and how long it takes to read.
//! - [`grade_activity`] grades a learner's run of an activity (a `Game` card game), and
//!   [`learner_activity`] takes its answer key out before a learner gets it.
//! - [`immersive`] is deck format 2, the Forge Immersive lessons: scenes, beats, scene
//!   kits, interactions, the edit operations and the beat plan.
//! - [`grade_quiz`] grades a learner's attempt at a quiz (`assessments.Quiz`), the one
//!   grader the server and the apps share.
//!
//! Rules for anything added here: no I/O, no clock, no randomness, deterministic output.
//! A change to what parses bumps [`FORMAT_VERSION`] and gets an upgrade in [`parse`].
//!
//! Video is never uploaded to the platform: a video block holds a Vimeo (or YouTube) link.

mod activity;
mod answer;
mod check;
mod deck;
pub mod games;
pub mod immersive;
mod quiz;
mod spelling;
mod video;
mod voices;

use std::fmt;

pub use activity::{
    grade_activity, grade_activity_json, learner_activity, pass_mark, percent, ActivityGrade,
    ItemMark, Responses, ACTIVITY_KINDS, MAX_ACTIVITY_BYTES, MAX_MATCH_ATTEMPTS,
    MAX_RESPONSE_BYTES,
};
pub use answer::{grade, grade_json, learner_deck, learner_json, Grade};
pub use check::{check, CheckContext, Issue, Severity};
pub use deck::{
    is_hex_color, Background, Block, Choice, Deck, Layout, Narration, Slide, Tone, Transition,
    DEFAULT_QUESTION_XP,
};
pub use quiz::{
    grade_quiz, grade_quiz_json, parse_questions, parse_responses, quiz_answer_correct,
    quiz_answer_correct_json, quiz_percent, QuestionMark, QuestionType, QuizGrade, QuizOption,
    QuizQuestion, QuizResponse, MAX_QUIZ_BYTES, MAX_QUIZ_ID_CHARS, MAX_QUIZ_QUESTIONS,
    MAX_QUIZ_RESPONSE_BYTES, QUESTION_TYPES,
};
pub use spelling::misspelled;
pub use video::{video_host, VideoHost};
pub use voices::{builtin_voice, is_known_voice, Gender, Voice, DEFAULT_VOICE, VOICES};

/// The deck format this crate writes. Decks of an older format are upgraded on parse.
pub const FORMAT_VERSION: u32 = 1;

/// Hard limits, so parsing and checking an untrusted deck costs bounded work.
pub const MAX_DECK_BYTES: usize = 2 * 1024 * 1024;
pub const MAX_SLIDES: usize = 200;
pub const MAX_BLOCKS_PER_SLIDE: usize = 20;
pub const MAX_BULLETS: usize = 12;
pub const MAX_TITLE_CHARS: usize = 200;
pub const MAX_TEXT_CHARS: usize = 4_000;
pub const MAX_SCRIPT_CHARS: usize = 5_000;
pub const MAX_ID_CHARS: usize = 64;
pub const MAX_CHOICES: usize = 6;
pub const MAX_QUESTION_XP: u32 = 100;

/// Words a learner reads per minute, for [`stats`].
pub const READING_WPM: usize = 200;
/// Words a narrator speaks per minute, for [`stats`].
pub const SPEAKING_WPM: usize = 150;
/// A slide with more words than this gets a "split it" warning.
pub const WORDS_PER_SLIDE_WARNING: usize = 120;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum DeckError {
    /// Not JSON, or not the deck shape. The message is safe to show to an author.
    Malformed(String),
    /// Valid shape, but over a limit or internally inconsistent.
    Invalid(String),
}

impl fmt::Display for DeckError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            DeckError::Malformed(why) | DeckError::Invalid(why) => f.write_str(why),
        }
    }
}

impl std::error::Error for DeckError {}

/// Parse and validate a deck from JSON text.
pub fn parse(json: &str) -> Result<Deck, DeckError> {
    if json.len() > MAX_DECK_BYTES {
        return Err(DeckError::Invalid(format!(
            "The deck is larger than {} MB.",
            MAX_DECK_BYTES / (1024 * 1024)
        )));
    }
    let raw: serde_json::Value = serde_json::from_str(json)
        .map_err(|e| DeckError::Malformed(format!("Not valid JSON: {e}")))?;
    let format = raw
        .get("format")
        .and_then(serde_json::Value::as_u64)
        .ok_or_else(|| DeckError::Malformed("The deck has no `format` number.".into()))?;
    if format == 0 || format > u64::from(FORMAT_VERSION) {
        return Err(DeckError::Invalid(format!(
            "Deck format {format} is not supported; this version reads up to {FORMAT_VERSION}."
        )));
    }
    let deck: Deck = serde_json::from_value(raw)
        .map_err(|e| DeckError::Malformed(format!("The deck's shape is wrong: {e}")))?;
    deck.validate()?;
    Ok(deck)
}

/// [`parse`], then write the deck back as canonical JSON (the form the server stores).
pub fn normalize_json(json: &str) -> Result<String, DeckError> {
    let deck = parse(json)?;
    serde_json::to_string(&deck).map_err(|e| DeckError::Malformed(e.to_string()))
}

/// What a deck costs to narrate and how long it takes.
#[derive(Debug, Clone, PartialEq, Eq, serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Stats {
    pub slides: usize,
    pub visible_slides: usize,
    pub words: usize,
    /// Characters of narration script on visible slides: what text-to-speech bills.
    pub narration_chars: usize,
    pub narrated_slides: usize,
    pub questions: usize,
    pub videos: usize,
    pub pictures: usize,
    /// Rough minutes for a learner: reading the words plus listening to the narration.
    pub estimated_minutes: usize,
}

pub fn stats(deck: &Deck) -> Stats {
    let mut s = Stats {
        slides: deck.slides.len(),
        visible_slides: 0,
        words: 0,
        narration_chars: 0,
        narrated_slides: 0,
        questions: 0,
        videos: 0,
        pictures: 0,
        estimated_minutes: 0,
    };
    let mut spoken_words = 0;
    for slide in deck.slides.iter().filter(|s| !s.hidden) {
        s.visible_slides += 1;
        s.words += slide.word_count();
        if let Some(n) = slide
            .narration
            .as_ref()
            .filter(|n| !n.script.trim().is_empty())
        {
            s.narrated_slides += 1;
            s.narration_chars += n.script.chars().count();
            spoken_words += words(&n.script);
        }
        for block in &slide.blocks {
            match block {
                Block::Check { .. } | Block::Question { .. } => s.questions += 1,
                Block::Video { .. } => s.videos += 1,
                Block::Picture { .. } => s.pictures += 1,
                _ => {}
            }
        }
    }
    let reading = s.words.div_ceil(READING_WPM);
    let listening = spoken_words.div_ceil(SPEAKING_WPM);
    s.estimated_minutes = (reading + listening).max(usize::from(s.visible_slides > 0));
    s
}

pub(crate) fn words(text: &str) -> usize {
    text.split_whitespace().count()
}

/// JSON in, JSON out, for the WebAssembly and Python bindings.
///
/// `context` may be empty (no server knowledge). Returns the checklist as a JSON array.
pub fn check_json(deck: &str, context: &str) -> Result<String, DeckError> {
    let deck = parse(deck)?;
    let ctx: CheckContext = if context.trim().is_empty() {
        CheckContext::default()
    } else {
        serde_json::from_str(context)
            .map_err(|e| DeckError::Malformed(format!("The check context is wrong: {e}")))?
    };
    serde_json::to_string(&check(&deck, &ctx)).map_err(|e| DeckError::Malformed(e.to_string()))
}

/// [`stats`] of a deck given as JSON text, as JSON text.
pub fn stats_json(deck: &str) -> Result<String, DeckError> {
    let deck = parse(deck)?;
    serde_json::to_string(&stats(&deck)).map_err(|e| DeckError::Malformed(e.to_string()))
}

/// The narration voice catalog as JSON, for the voice picker.
pub fn voices_json() -> String {
    serde_json::to_string(VOICES).expect("the voice catalog serializes")
}
