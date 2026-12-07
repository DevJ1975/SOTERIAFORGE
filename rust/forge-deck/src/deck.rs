//! The deck document: slides made of layout slots filled with blocks.

use std::collections::BTreeSet;

use serde::{Deserialize, Serialize};

use crate::video::video_host;
use crate::{
    words, DeckError, FORMAT_VERSION, MAX_BLOCKS_PER_SLIDE, MAX_BULLETS, MAX_CHOICES, MAX_ID_CHARS,
    MAX_QUESTION_XP, MAX_SCRIPT_CHARS, MAX_SLIDES, MAX_TEXT_CHARS, MAX_TITLE_CHARS,
};

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Deck {
    /// Format version of this document; written as [`FORMAT_VERSION`].
    #[serde(serialize_with = "current_format")]
    pub format: u32,
    pub slides: Vec<Slide>,
}

fn current_format<S: serde::Serializer>(_: &u32, s: S) -> Result<S::Ok, S::Error> {
    s.serialize_u32(FORMAT_VERSION)
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
pub struct Slide {
    pub id: String,
    #[serde(default)]
    pub title: String,
    #[serde(default)]
    pub layout: Layout,
    #[serde(default)]
    pub blocks: Vec<Block>,
    /// Shown to authors only, never to learners.
    #[serde(default, skip_serializing_if = "String::is_empty")]
    pub notes: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub narration: Option<Narration>,
    /// Kept in the deck but skipped by the player.
    #[serde(default, skip_serializing_if = "is_false")]
    pub hidden: bool,
    /// How the slide comes in when the learner moves to it.
    #[serde(default, skip_serializing_if = "Transition::is_none")]
    pub transition: Transition,
    /// Behind everything on the slide. None is the tenant's theme background.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub background: Option<Background>,
}

/// Slide transitions the player knows. Players honour "reduce motion" by fading instead.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Transition {
    #[default]
    None,
    Fade,
    Slide,
    Zoom,
    Wipe,
}

impl Transition {
    fn is_none(&self) -> bool {
        *self == Transition::None
    }
}

/// A slide background: a solid colour or one of the tenant's pictures.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum Background {
    /// `#RRGGBB`. The player picks dark or light text so it stays readable.
    Color { color: String },
    /// `asset:<uuid>`. `dim` darkens the picture so text on top stays readable.
    Picture {
        #[serde(rename = "assetRef", default)]
        asset_ref: String,
        #[serde(default = "yes")]
        dim: bool,
    },
}

fn yes() -> bool {
    true
}

/// True for `#RRGGBB` (hex digits, either case).
pub fn is_hex_color(value: &str) -> bool {
    value.len() == 7 && value.starts_with('#') && value[1..].bytes().all(|b| b.is_ascii_hexdigit())
}

fn is_false(b: &bool) -> bool {
    !*b
}

/// Layouts decide where blocks go; authors never place anything by pixel.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Layout {
    /// A big title, optional subtitle text.
    Title,
    /// Title, then blocks stacked.
    #[default]
    Content,
    /// Title, then a picture or video beside text.
    MediaLeft,
    MediaRight,
    /// One picture or video filling the slide.
    FullMedia,
    /// A question or game on its own.
    Activity,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
pub struct Narration {
    pub script: String,
    /// A voice key from the tenant's voice list; empty means the tenant default.
    #[serde(default, skip_serializing_if = "String::is_empty")]
    pub voice: String,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Tone {
    Hazard,
    Tip,
    Rule,
}

/// One thing on a slide. Tagged by `type` in JSON.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum Block {
    Text {
        id: String,
        text: String,
    },
    Bullets {
        id: String,
        items: Vec<String>,
    },
    /// A tenant picture, by its asset ref (`asset:<uuid>`). Empty until one is chosen.
    Picture {
        id: String,
        #[serde(default, rename = "assetRef")]
        asset_ref: String,
        /// Description for screen readers. Required to publish.
        #[serde(default)]
        alt: String,
    },
    /// A Vimeo (or YouTube) link. Videos are never uploaded to the platform.
    Video {
        id: String,
        #[serde(default)]
        url: String,
        /// Completion needs the video watched to the end.
        #[serde(default, rename = "mustFinish", skip_serializing_if = "is_false")]
        must_finish: bool,
    },
    Callout {
        id: String,
        tone: Tone,
        text: String,
    },
    /// A knowledge check: a question in the lesson's quiz, by its question id.
    Check {
        id: String,
        #[serde(rename = "questionId")]
        question_id: String,
    },
    /// A card game, by the game's id.
    Game {
        id: String,
        #[serde(rename = "gameId")]
        game_id: String,
    },
    /// "I understand" sign-off the learner must press to continue.
    Acknowledge {
        id: String,
        text: String,
    },
    /// A question written on the slide and answered there, worth `xp` when the first
    /// answer is right. Learners never receive `correct` or `explain` with the deck
    /// ([`crate::learner_deck`]); the server grades with [`crate::grade`].
    Question {
        id: String,
        #[serde(default)]
        prompt: String,
        #[serde(default)]
        choices: Vec<Choice>,
        /// Ids of the right choices.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        correct: Vec<String>,
        /// "Choose all that apply": more than one choice may be right.
        #[serde(default, skip_serializing_if = "is_false")]
        multiple: bool,
        /// Shown after the learner answers.
        #[serde(default, skip_serializing_if = "String::is_empty")]
        explain: String,
        #[serde(default = "default_xp")]
        xp: u32,
    },
}

/// One answer a learner can pick in a [`Block::Question`].
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Choice {
    pub id: String,
    #[serde(default)]
    pub text: String,
}

/// XP a question is worth when the author doesn't say.
pub const DEFAULT_QUESTION_XP: u32 = 10;

fn default_xp() -> u32 {
    DEFAULT_QUESTION_XP
}

impl Block {
    pub fn id(&self) -> &str {
        match self {
            Block::Text { id, .. }
            | Block::Bullets { id, .. }
            | Block::Picture { id, .. }
            | Block::Video { id, .. }
            | Block::Callout { id, .. }
            | Block::Check { id, .. }
            | Block::Game { id, .. }
            | Block::Acknowledge { id, .. }
            | Block::Question { id, .. } => id,
        }
    }

    /// The words a learner reads in this block.
    pub fn word_count(&self) -> usize {
        match self {
            Block::Text { text, .. }
            | Block::Callout { text, .. }
            | Block::Acknowledge { text, .. } => words(text),
            Block::Bullets { items, .. } => items.iter().map(|i| words(i)).sum(),
            Block::Question {
                prompt, choices, ..
            } => words(prompt) + choices.iter().map(|c| words(&c.text)).sum::<usize>(),
            _ => 0,
        }
    }
}

impl Slide {
    pub fn word_count(&self) -> usize {
        words(&self.title) + self.blocks.iter().map(Block::word_count).sum::<usize>()
    }
}

fn check_id(what: &str, id: &str) -> Result<(), DeckError> {
    let ok = !id.is_empty()
        && id.len() <= MAX_ID_CHARS
        && id
            .chars()
            .all(|c| c.is_ascii_alphanumeric() || c == '-' || c == '_');
    if ok {
        Ok(())
    } else {
        Err(DeckError::Invalid(format!(
            "{what} id {id:?} must be 1 to {MAX_ID_CHARS} letters, digits, '-' or '_'."
        )))
    }
}

fn check_len(what: &str, text: &str, max: usize) -> Result<(), DeckError> {
    if text.chars().count() > max {
        return Err(DeckError::Invalid(format!(
            "{what} is longer than {max} characters."
        )));
    }
    if text
        .chars()
        .any(|c| c.is_control() && c != '\n' && c != '\t')
    {
        return Err(DeckError::Invalid(format!(
            "{what} contains control characters."
        )));
    }
    Ok(())
}

impl Deck {
    pub(crate) fn validate(&self) -> Result<(), DeckError> {
        if self.slides.len() > MAX_SLIDES {
            return Err(DeckError::Invalid(format!(
                "A deck can have at most {MAX_SLIDES} slides."
            )));
        }
        let mut ids = BTreeSet::new();
        for (n, slide) in self.slides.iter().enumerate() {
            let at = format!("Slide {}", n + 1);
            check_id(&at, &slide.id)?;
            if !ids.insert(slide.id.as_str()) {
                return Err(DeckError::Invalid(format!(
                    "{at}: id {:?} is used twice.",
                    slide.id
                )));
            }
            check_len(&format!("{at}: the title"), &slide.title, MAX_TITLE_CHARS)?;
            check_len(&format!("{at}: the notes"), &slide.notes, MAX_TEXT_CHARS)?;
            if let Some(n) = &slide.narration {
                check_len(
                    &format!("{at}: the narration script"),
                    &n.script,
                    MAX_SCRIPT_CHARS,
                )?;
                check_len(&format!("{at}: the voice"), &n.voice, MAX_ID_CHARS)?;
                if !n.voice.is_empty() && !crate::voices::is_known_voice(&n.voice) {
                    return Err(DeckError::Invalid(format!(
                        "{at}: {:?} isn't one of the narration voices.",
                        n.voice
                    )));
                }
            }
            match &slide.background {
                Some(Background::Color { color }) if !is_hex_color(color) => {
                    return Err(DeckError::Invalid(format!(
                        "{at}: the background colour must look like #1A2B3C."
                    )));
                }
                Some(Background::Picture { asset_ref, .. })
                    if !asset_ref.is_empty() && !is_asset_ref(asset_ref) =>
                {
                    return Err(DeckError::Invalid(format!(
                        "{at}: the background picture must be one of your uploaded pictures."
                    )));
                }
                _ => {}
            }
            if slide.blocks.len() > MAX_BLOCKS_PER_SLIDE {
                return Err(DeckError::Invalid(format!(
                    "{at} has more than {MAX_BLOCKS_PER_SLIDE} items."
                )));
            }
            for block in &slide.blocks {
                check_id(&format!("{at}: an item"), block.id())?;
                if !ids.insert(block.id()) {
                    return Err(DeckError::Invalid(format!(
                        "{at}: id {:?} is used twice.",
                        block.id()
                    )));
                }
                self.validate_block(&at, block)?;
            }
        }
        Ok(())
    }

    fn validate_block(&self, at: &str, block: &Block) -> Result<(), DeckError> {
        match block {
            Block::Text { text, .. }
            | Block::Callout { text, .. }
            | Block::Acknowledge { text, .. } => {
                check_len(&format!("{at}: text"), text, MAX_TEXT_CHARS)
            }
            Block::Bullets { items, .. } => {
                if items.len() > MAX_BULLETS {
                    return Err(DeckError::Invalid(format!(
                        "{at}: a list has more than {MAX_BULLETS} items."
                    )));
                }
                items
                    .iter()
                    .try_for_each(|i| check_len(&format!("{at}: a list item"), i, MAX_TITLE_CHARS))
            }
            Block::Picture { asset_ref, alt, .. } => {
                if !asset_ref.is_empty() && !is_asset_ref(asset_ref) {
                    return Err(DeckError::Invalid(format!(
                        "{at}: a picture must be one of your uploaded pictures."
                    )));
                }
                check_len(&format!("{at}: a picture description"), alt, 500)
            }
            Block::Video { url, .. } => {
                if !url.is_empty() && video_host(url).is_none() {
                    return Err(DeckError::Invalid(format!(
                        "{at}: videos must be a Vimeo or YouTube link (https)."
                    )));
                }
                Ok(())
            }
            Block::Check { question_id, .. } => check_id(&format!("{at}: a question"), question_id),
            Block::Question {
                prompt,
                choices,
                correct,
                multiple,
                explain,
                xp,
                ..
            } => {
                check_len(&format!("{at}: a question"), prompt, MAX_TITLE_CHARS * 2)?;
                check_len(&format!("{at}: an explanation"), explain, MAX_TEXT_CHARS)?;
                if choices.len() > MAX_CHOICES {
                    return Err(DeckError::Invalid(format!(
                        "{at}: a question can have at most {MAX_CHOICES} answers."
                    )));
                }
                let mut seen = BTreeSet::new();
                for c in choices {
                    check_id(&format!("{at}: an answer"), &c.id)?;
                    if !seen.insert(c.id.as_str()) {
                        return Err(DeckError::Invalid(format!(
                            "{at}: answer id {:?} is used twice.",
                            c.id
                        )));
                    }
                    check_len(&format!("{at}: an answer"), &c.text, MAX_TITLE_CHARS)?;
                }
                let mut right = BTreeSet::new();
                for id in correct {
                    if !seen.contains(id.as_str()) || !right.insert(id.as_str()) {
                        return Err(DeckError::Invalid(format!(
                            "{at}: a question's right answer must be one of its answers."
                        )));
                    }
                }
                if !multiple && correct.len() > 1 {
                    return Err(DeckError::Invalid(format!(
                        "{at}: a question with one right answer has more than one ticked."
                    )));
                }
                if *xp > MAX_QUESTION_XP {
                    return Err(DeckError::Invalid(format!(
                        "{at}: a question is worth at most {MAX_QUESTION_XP} XP."
                    )));
                }
                Ok(())
            }
            Block::Game { game_id, .. } => {
                if is_uuid(game_id) {
                    Ok(())
                } else {
                    Err(DeckError::Invalid(format!(
                        "{at}: a game must point at one of your games."
                    )))
                }
            }
        }
    }
}

/// `asset:<uuid>`, the form `apps.assets` gives a tenant's uploads.
pub(crate) fn is_asset_ref(value: &str) -> bool {
    value.strip_prefix("asset:").is_some_and(is_uuid)
}

pub(crate) fn is_uuid(value: &str) -> bool {
    let b = value.as_bytes();
    b.len() == 36
        && b.iter().enumerate().all(|(i, c)| match i {
            8 | 13 | 18 | 23 => *c == b'-',
            _ => c.is_ascii_hexdigit(),
        })
}
