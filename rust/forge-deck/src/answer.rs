//! What a learner receives, and grading their answers.
//!
//! The deck the editor stores holds the right answers. A learner's copy never does:
//! [`learner_deck`] takes out right answers, explanations, author notes and hidden
//! slides, and the server grades each answer with [`grade`].

use std::collections::BTreeSet;

use serde::Serialize;

use crate::{parse, Block, Deck, DeckError};

/// The deck as a learner plays it.
pub fn learner_deck(deck: &Deck) -> Deck {
    let mut out = deck.clone();
    out.slides.retain(|s| !s.hidden);
    for slide in &mut out.slides {
        slide.notes.clear();
        for block in &mut slide.blocks {
            if let Block::Question {
                correct, explain, ..
            } = block
            {
                correct.clear();
                explain.clear();
            }
        }
    }
    out
}

/// The result of one answer.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Grade {
    pub correct: bool,
    /// The right choices, so the player can show them once the question is solved.
    pub correct_choice_ids: Vec<String>,
    pub explain: String,
    /// What the question is worth on a right first answer.
    pub xp: u32,
}

/// Grade `chosen` for the question block `block_id` on a slide learners see.
///
/// Errors when there is no such question, or the answer isn't one the learner could give
/// (an unknown choice, nothing chosen, or several on a one-answer question).
pub fn grade(deck: &Deck, block_id: &str, chosen: &[String]) -> Result<Grade, DeckError> {
    let question = deck
        .slides
        .iter()
        .filter(|s| !s.hidden)
        .flat_map(|s| &s.blocks)
        .find(|b| b.id() == block_id);
    let Some(Block::Question {
        choices,
        correct,
        multiple,
        explain,
        xp,
        ..
    }) = question
    else {
        return Err(DeckError::Invalid(
            "There is no such question in this lesson.".into(),
        ));
    };
    let offered: BTreeSet<&str> = choices.iter().map(|c| c.id.as_str()).collect();
    let picked: BTreeSet<&str> = chosen.iter().map(String::as_str).collect();
    if picked.is_empty() || picked.len() != chosen.len() || !picked.is_subset(&offered) {
        return Err(DeckError::Invalid("Pick one of the answers.".into()));
    }
    if !multiple && picked.len() > 1 {
        return Err(DeckError::Invalid("Pick just one answer.".into()));
    }
    let right: BTreeSet<&str> = correct.iter().map(String::as_str).collect();
    Ok(Grade {
        correct: !right.is_empty() && picked == right,
        correct_choice_ids: correct.clone(),
        explain: explain.clone(),
        xp: *xp,
    })
}

/// [`learner_deck`] for a deck given as JSON text, as JSON text.
pub fn learner_json(deck: &str) -> Result<String, DeckError> {
    let deck = parse(deck)?;
    serde_json::to_string(&learner_deck(&deck)).map_err(|e| DeckError::Malformed(e.to_string()))
}

/// [`grade`] with JSON in and out. `chosen` is a JSON array of choice ids.
pub fn grade_json(deck: &str, block_id: &str, chosen: &str) -> Result<String, DeckError> {
    let deck = parse(deck)?;
    let chosen: Vec<String> = serde_json::from_str(chosen)
        .map_err(|_| DeckError::Malformed("The answer must be a list of choice ids.".into()))?;
    if chosen.len() > crate::MAX_CHOICES {
        return Err(DeckError::Invalid("Pick one of the answers.".into()));
    }
    let g = grade(&deck, block_id, &chosen)?;
    serde_json::to_string(&g).map_err(|e| DeckError::Malformed(e.to_string()))
}
