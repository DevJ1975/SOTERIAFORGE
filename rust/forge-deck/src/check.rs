//! The publish checklist: what a person should fix before learners see the deck.

use std::collections::BTreeSet;

use serde::{Deserialize, Serialize};

use crate::video::{video_host, VideoHost};
use crate::{Block, Deck, Layout, WORDS_PER_SLIDE_WARNING};

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Severity {
    /// Publishing is refused until it is fixed.
    Blocker,
    /// Shown, but the author may publish anyway.
    Warning,
}

/// One line of the checklist. `message` is plain words for the author.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Issue {
    pub severity: Severity,
    /// Stable machine key, e.g. `missing_alt`.
    pub code: &'static str,
    pub message: String,
    /// Where the "Fix" button goes. None for the whole deck.
    pub slide_id: Option<String>,
    pub block_id: Option<String>,
}

/// What the server knows that the deck alone doesn't. Each list, when given, is the
/// complete set the deck may point at; a reference outside it is a blocker.
#[derive(Debug, Clone, Default, PartialEq, Eq, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
pub struct CheckContext {
    /// Question ids in the lesson's quiz.
    #[serde(default)]
    pub question_ids: Option<BTreeSet<String>>,
    /// Questions in the lesson's quiz that have no right answer set.
    #[serde(default)]
    pub unanswered_question_ids: BTreeSet<String>,
    /// Game ids in the tenant.
    #[serde(default)]
    pub game_ids: Option<BTreeSet<String>>,
}

struct Out<'a> {
    issues: Vec<Issue>,
    slide: Option<&'a str>,
    n: usize,
}

impl Out<'_> {
    fn push(
        &mut self,
        severity: Severity,
        code: &'static str,
        block: Option<&str>,
        message: String,
    ) {
        let message = if self.slide.is_some() {
            format!("Slide {}: {message}", self.n)
        } else {
            message
        };
        self.issues.push(Issue {
            severity,
            code,
            message,
            slide_id: self.slide.map(str::to_owned),
            block_id: block.map(str::to_owned),
        });
    }
}

/// Every issue in the deck, blockers first, then in slide order.
pub fn check(deck: &Deck, ctx: &CheckContext) -> Vec<Issue> {
    let mut out = Out {
        issues: Vec::new(),
        slide: None,
        n: 0,
    };
    if deck.slides.iter().all(|s| s.hidden) {
        out.push(
            Severity::Blocker,
            "empty_deck",
            None,
            "Add at least one slide.".into(),
        );
    }
    let mut unnarrated = 0;
    for (i, slide) in deck.slides.iter().enumerate().filter(|(_, s)| !s.hidden) {
        out.slide = Some(&slide.id);
        out.n = i + 1;
        if slide.title.trim().is_empty() {
            out.push(
                Severity::Blocker,
                "missing_title",
                None,
                "give the slide a title.".into(),
            );
        }
        if slide.blocks.is_empty() && slide.layout != Layout::Title {
            out.push(
                Severity::Warning,
                "empty_slide",
                None,
                "the slide has nothing on it yet.".into(),
            );
        }
        let words = slide.word_count();
        if words > WORDS_PER_SLIDE_WARNING {
            out.push(
                Severity::Warning,
                "too_much_text",
                None,
                format!("{words} words is a lot for one slide. Try splitting it in two."),
            );
        }
        if slide
            .narration
            .as_ref()
            .is_none_or(|n| n.script.trim().is_empty())
        {
            unnarrated += 1;
        }
        for block in &slide.blocks {
            let id = Some(block.id());
            match block {
                Block::Text { text, .. }
                | Block::Callout { text, .. }
                | Block::Acknowledge { text, .. }
                    if text.trim().is_empty() =>
                {
                    out.push(Severity::Warning, "empty_text", id, "a text box is empty.".into());
                }
                Block::Bullets { items, .. } if items.iter().all(|i| i.trim().is_empty()) => {
                    out.push(Severity::Warning, "empty_text", id, "a list is empty.".into());
                }
                Block::Picture { asset_ref, alt, .. } => {
                    if asset_ref.is_empty() {
                        out.push(Severity::Blocker, "picture_missing", id, "choose a picture or remove the empty one.".into());
                    }
                    if alt.trim().is_empty() {
                        out.push(Severity::Blocker, "missing_alt", id, "describe the picture for people who can't see it.".into());
                    }
                }
                Block::Video { url, .. } => match video_host(url) {
                    None => out.push(Severity::Blocker, "video_missing", id, "paste the Vimeo link.".into()),
                    Some(VideoHost::Youtube) => out.push(
                        Severity::Warning,
                        "youtube_link",
                        id,
                        "this is a YouTube link. Vimeo is the standard; an unlisted YouTube video plays for anyone who has the link.".into(),
                    ),
                    Some(VideoHost::Vimeo) => {}
                },
                Block::Check { question_id, .. } => {
                    if ctx.question_ids.as_ref().is_some_and(|q| !q.contains(question_id)) {
                        out.push(Severity::Blocker, "question_missing", id, "this question was deleted. Add it again or remove it.".into());
                    } else if ctx.unanswered_question_ids.contains(question_id) {
                        out.push(Severity::Blocker, "question_unanswered", id, "tick the right answer to the question.".into());
                    }
                }
                Block::Game { game_id, .. }
                    if ctx.game_ids.as_ref().is_some_and(|g| !g.contains(game_id)) =>
                {
                    out.push(
                        Severity::Blocker,
                        "game_missing",
                        id,
                        "this game was deleted. Pick another or remove it.".into(),
                    );
                }
                _ => {}
            }
        }
    }
    out.slide = None;
    if unnarrated > 0 && unnarrated < deck.slides.iter().filter(|s| !s.hidden).count() {
        out.push(
            Severity::Warning,
            "missing_voice",
            None,
            format!("{unnarrated} slides have no voice yet. That's fine if you meant it."),
        );
    }
    // Stable: blockers first, slide order kept within each severity.
    out.issues.sort_by_key(|i| i.severity);
    out.issues
}

impl Issue {
    pub fn is_blocker(&self) -> bool {
        self.severity == Severity::Blocker
    }
}
