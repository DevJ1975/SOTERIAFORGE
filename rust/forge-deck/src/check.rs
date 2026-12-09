//! The publish checklist: what a person should fix before learners see the deck.

use std::collections::BTreeSet;

use serde::{Deserialize, Serialize};

use crate::spelling::{misspelled, suggestion};
use crate::video::{video_host, VideoHost};
use crate::{Background, Block, Deck, Layout, Slide, WORDS_PER_SLIDE_WARNING};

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
    /// For `spelling`: the words to underline.
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub words: Vec<String>,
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
    /// The tenant's own words (site and product names) the spell check accepts. Lower case.
    #[serde(default)]
    pub extra_words: BTreeSet<String>,
}

/// The texts on a slide a learner reads or hears, with the block each belongs to.
fn texts(slide: &Slide) -> Vec<(Option<&str>, String)> {
    let mut out = vec![(None, slide.title.clone())];
    for block in &slide.blocks {
        let text = match block {
            Block::Text { text, .. }
            | Block::Callout { text, .. }
            | Block::Acknowledge { text, .. } => text.clone(),
            Block::Bullets { items, .. } => items.join("\n"),
            Block::Picture { alt, .. } => alt.clone(),
            Block::Question {
                prompt,
                choices,
                explain,
                ..
            } => {
                let mut all = vec![prompt.as_str()];
                all.extend(choices.iter().map(|c| c.text.as_str()));
                all.push(explain);
                all.join("\n")
            }
            _ => continue,
        };
        out.push((Some(block.id()), text));
    }
    if let Some(n) = &slide.narration {
        out.push((None, n.script.clone()));
    }
    out
}

fn spelling(out: &mut Out<'_>, slide: &Slide, extra: &BTreeSet<String>) {
    let mut by_place: Vec<(Option<&str>, Vec<String>)> = Vec::new();
    for (block, text) in texts(slide) {
        let words = misspelled(&text, extra);
        if words.is_empty() {
            continue;
        }
        match by_place.iter_mut().find(|(b, _)| *b == block) {
            Some((_, list)) => {
                for w in words {
                    if !list.contains(&w) {
                        list.push(w);
                    }
                }
            }
            None => by_place.push((block, words)),
        }
    }
    for (block, words) in by_place {
        let shown: Vec<String> = words
            .iter()
            .take(5)
            .map(|w| match suggestion(w) {
                Some(s) => format!("\u{201c}{w}\u{201d} ({s}?)"),
                None => format!("\u{201c}{w}\u{201d}"),
            })
            .collect();
        let more = if words.len() > 5 {
            format!(" and {} more", words.len() - 5)
        } else {
            String::new()
        };
        out.push(
            Severity::Warning,
            "spelling",
            block,
            format!("check the spelling of {}{more}.", shown.join(", ")),
        );
        if let Some(last) = out.issues.last_mut() {
            last.words = words;
        }
    }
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
            words: Vec::new(),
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
        if matches!(&slide.background, Some(Background::Picture { asset_ref, .. }) if asset_ref.is_empty())
        {
            out.push(
                Severity::Blocker,
                "background_missing",
                None,
                "choose a background picture or switch the background off.".into(),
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
                Block::Question {
                    prompt,
                    choices,
                    correct,
                    ..
                } => {
                    if prompt.trim().is_empty() {
                        out.push(Severity::Blocker, "question_prompt_missing", id, "write the question.".into());
                    }
                    if choices.len() < 2 {
                        out.push(Severity::Blocker, "question_choices", id, "give the question at least two answers.".into());
                    } else if choices.iter().any(|c| c.text.trim().is_empty()) {
                        out.push(Severity::Blocker, "question_choice_empty", id, "an answer is empty. Fill it in or remove it.".into());
                    }
                    if correct.is_empty() {
                        out.push(Severity::Blocker, "question_unanswered", id, "tick the right answer to the question.".into());
                    } else if correct.len() == choices.len() && choices.len() > 1 {
                        out.push(Severity::Warning, "question_all_right", id, "every answer is ticked as right, so nobody can get it wrong.".into());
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
        spelling(&mut out, slide, &ctx.extra_words);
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
