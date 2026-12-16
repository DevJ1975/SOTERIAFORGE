//! Forge Immersive lessons: deck format 2.
//!
//! A lesson is a list of **scenes**. A scene is a place (a forklift bay, a loading dock)
//! drawn by its **stage**, with **elements** pinned to named anchors of a scene kit, a
//! **panel** of ordinary deck blocks docked over it, and ordered **beats**. Each beat
//! frames a named camera, shows or hides elements, plays narration and may open an
//! **interaction** (a hazard hunt, a sequence, an inspection, a vote).
//!
//! Nothing in a lesson is placed by pixel: elements name anchors and beats name camera
//! framings, both defined once in a [`SceneKit`]. That is what lets Claude author lessons
//! through the Forge MCP without pushing pixels, and lets SwiftUI and the web draw the same
//! scene from the same [`plan`].
//!
//! - [`parse_lesson`] reads format 2, or upgrades a format 1 slide deck (each slide becomes
//!   a flat scene with one beat).
//! - [`check_against_kits`] checks anchors and cameras exist in the kits a lesson uses.
//! - [`learner_lesson`] takes out answer keys: hunt targets, sequence order, question
//!   answers, and every element a hunt asks learners to find (its anchor would give the
//!   answer away). The server sends those at reveal; the copy stays a valid lesson.
//! - [`apply_ops`] is the one edit API the Mac studio and Claude both use.
//! - [`plan`] works out what is on screen at a beat; renderers only draw the plan.
//! - [`grade_hunt`], [`grade_sequence`], [`grade_inspect`] grade interactions.

mod grade;
mod kit;
mod ops;
mod plan;

use std::collections::{BTreeMap, BTreeSet};

use serde::{Deserialize, Serialize};

use crate::deck::{is_asset_ref, validate_block};
use crate::{
    is_hex_color, parse, Background, Block, Deck, DeckError, Layout, Narration, Transition,
    MAX_BLOCKS_PER_SLIDE, MAX_ID_CHARS, MAX_SCRIPT_CHARS, MAX_TEXT_CHARS, MAX_TITLE_CHARS,
};

pub use grade::{
    grade_answer, grade_answer_json, grade_hunt, grade_hunt_json, grade_inspect, grade_sequence,
    Answer, Graded, HuntGrade, InteractionResult, SequenceGrade, Tap,
};
pub use kit::{
    normalize_kit_json, parse_kit, Anchor, Camera, KitKind, Region, SceneKit, MAX_ANCHORS,
    MAX_CAMERAS, WIDE_CAMERA,
};
pub use ops::{apply_ops, apply_ops_json, touched, Op, OpsResult};
pub use plan::{plan, plan_json, BeatPlan};

/// The lesson format this module writes.
pub const IMMERSIVE_FORMAT: u32 = 2;

pub const MAX_SCENES: usize = 120;
pub const MAX_BEATS: usize = 40;
pub const MAX_ELEMENTS: usize = 40;
pub const MAX_TARGETS: usize = 20;
pub const MAX_NEXT_RULES: usize = 8;
pub const MAX_TIME_LIMIT_S: u32 = 600;
pub const MAX_AUTO_ADVANCE_S: u32 = 300;
pub const MAX_INTERACTION_XP: u32 = 100;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Lesson {
    #[serde(serialize_with = "current_format")]
    pub format: u32,
    pub scenes: Vec<Scene>,
}

fn current_format<S: serde::Serializer>(_: &u32, s: S) -> Result<S::Ok, S::Error> {
    s.serialize_u32(IMMERSIVE_FORMAT)
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
pub struct Scene {
    pub id: String,
    #[serde(default)]
    pub title: String,
    pub stage: Stage,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub panel: Option<Panel>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub elements: Vec<Element>,
    pub beats: Vec<Beat>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub next: Vec<NextRule>,
    /// Shown to authors and the presenter only.
    #[serde(default, skip_serializing_if = "String::is_empty")]
    pub notes: String,
    #[serde(default, skip_serializing_if = "is_false")]
    pub hidden: bool,
    #[serde(default, skip_serializing_if = "Transition::is_none_pub")]
    pub transition: Transition,
}

fn is_false(b: &bool) -> bool {
    !*b
}

impl Transition {
    fn is_none_pub(&self) -> bool {
        *self == Transition::None
    }
}

/// What a scene is drawn on.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum Stage {
    /// An ordinary slide background: a colour, a picture, or the tenant theme.
    Flat {
        #[serde(default, skip_serializing_if = "Option::is_none")]
        background: Option<Background>,
    },
    /// 2.5D depth layers with parallax, from a `layered` kit.
    Layered {
        #[serde(rename = "kitRef")]
        kit_ref: String,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        ambience: Option<String>,
        #[serde(default)]
        mood: Mood,
    },
    /// A 360 photo, from a `panorama` kit.
    Panorama {
        #[serde(rename = "kitRef")]
        kit_ref: String,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        ambience: Option<String>,
        #[serde(default)]
        mood: Mood,
    },
    /// A looping clip, from a `video` kit.
    Video {
        #[serde(rename = "kitRef")]
        kit_ref: String,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        ambience: Option<String>,
        #[serde(default)]
        mood: Mood,
    },
}

impl Stage {
    /// The kit a stage draws, if any (`kit:<slug>`).
    pub fn kit_ref(&self) -> Option<&str> {
        match self {
            Stage::Flat { .. } => None,
            Stage::Layered { kit_ref, .. }
            | Stage::Panorama { kit_ref, .. }
            | Stage::Video { kit_ref, .. } => Some(kit_ref),
        }
    }

    fn ambience(&self) -> Option<&str> {
        match self {
            Stage::Flat { .. } => None,
            Stage::Layered { ambience, .. }
            | Stage::Panorama { ambience, .. }
            | Stage::Video { ambience, .. } => ambience.as_deref(),
        }
    }
}

/// Lighting the renderer applies over the stage.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Mood {
    #[default]
    Normal,
    Dim,
    Bright,
    Night,
}

/// Ordinary deck blocks docked over the stage.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
pub struct Panel {
    #[serde(default)]
    pub layout: Layout,
    #[serde(default)]
    pub dock: Dock,
    #[serde(default)]
    pub blocks: Vec<Block>,
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Dock {
    /// The panel is the whole slide (flat scenes, upgraded format 1 slides).
    Full,
    Leading,
    #[default]
    Trailing,
    Bottom,
}

/// A thing pinned to a kit anchor.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum Element {
    /// Tap to open: a label and a short detail.
    Hotspot {
        id: String,
        anchor: String,
        #[serde(default)]
        label: String,
        #[serde(default, skip_serializing_if = "String::is_empty")]
        detail: String,
    },
    /// A label always visible while shown.
    Label {
        id: String,
        anchor: String,
        text: String,
    },
    /// A hazard, tip or rule pinned to the scene.
    Callout {
        id: String,
        anchor: String,
        tone: crate::Tone,
        text: String,
    },
}

impl Element {
    pub fn id(&self) -> &str {
        match self {
            Element::Hotspot { id, .. }
            | Element::Label { id, .. }
            | Element::Callout { id, .. } => id,
        }
    }

    pub fn anchor(&self) -> &str {
        match self {
            Element::Hotspot { anchor, .. }
            | Element::Label { anchor, .. }
            | Element::Callout { anchor, .. } => anchor,
        }
    }

    /// Words for screen readers and the list fallback.
    pub fn text(&self) -> String {
        match self {
            Element::Hotspot { label, detail, .. } if detail.is_empty() => label.clone(),
            Element::Hotspot { label, detail, .. } => format!("{label}: {detail}"),
            Element::Label { text, .. } | Element::Callout { text, .. } => text.clone(),
        }
    }
}

/// One step inside a scene.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
pub struct Beat {
    pub id: String,
    /// A kit camera framing; none keeps the previous beat's (the first beat: `wide`).
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub camera: Option<String>,
    #[serde(default, skip_serializing_if = "Move::is_glide")]
    pub r#move: Move,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub show: Vec<String>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub hide: Vec<String>,
    /// How elements shown in this beat draw attention.
    #[serde(default, skip_serializing_if = "Emphasis::is_none")]
    pub emphasis: Emphasis,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub narration: Option<Narration>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub interaction: Option<Interaction>,
    /// Reveal the result of an earlier beat's interaction (its beat id).
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub reveal: Option<String>,
    /// Move on by itself after this many seconds (self-paced only; a presenter overrides).
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub auto_advance_s: Option<u32>,
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Move {
    #[default]
    Glide,
    Cut,
    Drift,
}

impl Move {
    fn is_glide(&self) -> bool {
        *self == Move::Glide
    }
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Emphasis {
    #[default]
    None,
    Pulse,
    Glow,
    Spotlight,
}

impl Emphasis {
    fn is_none(&self) -> bool {
        *self == Emphasis::None
    }
}

/// Something the learner does in a beat. Every kind has a list form for screen readers.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(
    tag = "type",
    rename_all = "snake_case",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub enum Interaction {
    /// Tap every hazard. `targets` are element ids: the answer key.
    Hunt {
        prompt: String,
        #[serde(default)]
        targets: Vec<String>,
        /// Hunts on the same scene may also say what is *not* a hazard, for the list form.
        #[serde(default, skip_serializing_if = "Vec::is_empty")]
        decoys: Vec<String>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        time_limit_s: Option<u32>,
        #[serde(default = "default_xp")]
        xp: u32,
    },
    /// Put the steps in order. `steps` are written in the right order; learners get them
    /// in a fixed shuffle.
    Sequence {
        prompt: String,
        steps: Vec<Step>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        time_limit_s: Option<u32>,
        #[serde(default = "default_xp")]
        xp: u32,
    },
    /// Open every listed hotspot before moving on.
    Inspect {
        prompt: String,
        hotspots: Vec<String>,
        #[serde(default = "default_xp")]
        xp: u32,
    },
    /// Choose what happens next. No right answer; `next` rules may branch on the choice.
    Vote {
        prompt: String,
        options: Vec<crate::Choice>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        time_limit_s: Option<u32>,
    },
}

fn default_xp() -> u32 {
    10
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Step {
    pub id: String,
    pub text: String,
}

/// Branching: after `when`, go to scene `goto`. Rules are tried in order.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct NextRule {
    pub when: When,
    pub goto: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct When {
    /// The beat whose interaction decides.
    pub beat: String,
    /// `passed`, `missed`, or (for a vote) an option id.
    pub result: String,
}

impl Scene {
    pub fn element(&self, id: &str) -> Option<&Element> {
        self.elements.iter().find(|e| e.id() == id)
    }

    pub fn beat(&self, id: &str) -> Option<&Beat> {
        self.beats.iter().find(|b| b.id == id)
    }

    /// Element ids a hunt in this scene asks learners to find.
    pub(crate) fn hunt_targets(&self) -> BTreeSet<&str> {
        self.beats
            .iter()
            .filter_map(|b| match &b.interaction {
                Some(Interaction::Hunt { targets, .. }) => Some(targets),
                _ => None,
            })
            .flatten()
            .map(String::as_str)
            .collect()
    }
}

impl Lesson {
    pub fn scene(&self, id: &str) -> Option<&Scene> {
        self.scenes.iter().find(|s| s.id == id)
    }

    /// Every kit the lesson draws, for prefetching.
    pub fn kit_refs(&self) -> BTreeSet<&str> {
        self.scenes
            .iter()
            .filter_map(|s| s.stage.kit_ref())
            .collect()
    }
}

// ---------------------------------------------------------------- parse and validate

/// Parse a lesson. Format 1 slide decks are upgraded; format 2 is validated as is.
pub fn parse_lesson(json: &str) -> Result<Lesson, DeckError> {
    if json.len() > crate::MAX_DECK_BYTES {
        return Err(DeckError::Invalid(format!(
            "The lesson is larger than {} MB.",
            crate::MAX_DECK_BYTES / (1024 * 1024)
        )));
    }
    let raw: serde_json::Value = serde_json::from_str(json)
        .map_err(|e| DeckError::Malformed(format!("Not valid JSON: {e}")))?;
    match raw.get("format").and_then(serde_json::Value::as_u64) {
        Some(1) => Ok(upgrade(&parse(json)?)),
        Some(2) => {
            let lesson: Lesson = serde_json::from_value(raw)
                .map_err(|e| DeckError::Malformed(format!("The lesson's shape is wrong: {e}")))?;
            lesson.validate()?;
            Ok(lesson)
        }
        Some(n) => Err(DeckError::Invalid(format!(
            "Lesson format {n} is not supported; this version reads up to {IMMERSIVE_FORMAT}."
        ))),
        None => Err(DeckError::Malformed(
            "The lesson has no `format` number.".into(),
        )),
    }
}

/// [`parse_lesson`], then canonical JSON.
pub fn normalize_lesson_json(json: &str) -> Result<String, DeckError> {
    to_json(&parse_lesson(json)?)
}

pub(crate) fn to_json<T: Serialize>(value: &T) -> Result<String, DeckError> {
    serde_json::to_string(value).map_err(|e| DeckError::Malformed(e.to_string()))
}

/// A format 1 slide deck as a format 2 lesson: each slide a flat scene, one beat.
pub fn upgrade(deck: &Deck) -> Lesson {
    Lesson {
        format: IMMERSIVE_FORMAT,
        scenes: deck
            .slides
            .iter()
            .map(|slide| Scene {
                id: slide.id.clone(),
                title: slide.title.clone(),
                stage: Stage::Flat {
                    background: slide.background.clone(),
                },
                panel: Some(Panel {
                    layout: slide.layout,
                    dock: Dock::Full,
                    blocks: slide.blocks.clone(),
                }),
                elements: Vec::new(),
                beats: vec![Beat {
                    id: format!("{}-b1", truncate_id(&slide.id, MAX_ID_CHARS - 3)),
                    camera: None,
                    r#move: Move::Glide,
                    show: Vec::new(),
                    hide: Vec::new(),
                    emphasis: Emphasis::None,
                    narration: slide.narration.clone(),
                    interaction: None,
                    reveal: None,
                    auto_advance_s: None,
                }],
                next: Vec::new(),
                notes: slide.notes.clone(),
                hidden: slide.hidden,
                transition: slide.transition,
            })
            .collect(),
    }
}

fn truncate_id(id: &str, max: usize) -> &str {
    // Ids are ASCII (validated), so a byte cut is a character cut.
    &id[..id.len().min(max)]
}

pub(crate) fn check_id(what: &str, id: &str) -> Result<(), DeckError> {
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

pub(crate) fn check_len(what: &str, text: &str, max: usize) -> Result<(), DeckError> {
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

/// `kit:<slug>`: lowercase letters, digits and '-'.
pub fn is_kit_ref(value: &str) -> bool {
    value.strip_prefix("kit:").is_some_and(is_slug)
}

pub(crate) fn is_slug(slug: &str) -> bool {
    !slug.is_empty()
        && slug.len() <= MAX_ID_CHARS
        && slug
            .bytes()
            .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-')
}

/// Ambient sound: an uploaded clip (`asset:<uuid>`) or a built-in loop (`sound:<slug>`).
fn is_ambience_ref(value: &str) -> bool {
    is_asset_ref(value) || value.strip_prefix("sound:").is_some_and(is_slug)
}

fn bad(at: &str, why: &str) -> DeckError {
    DeckError::Invalid(format!("{at}: {why}"))
}

impl Lesson {
    pub(crate) fn validate(&self) -> Result<(), DeckError> {
        if self.scenes.is_empty() {
            return Err(DeckError::Invalid(
                "A lesson needs at least one scene.".into(),
            ));
        }
        if self.scenes.len() > MAX_SCENES {
            return Err(DeckError::Invalid(format!(
                "A lesson can have at most {MAX_SCENES} scenes."
            )));
        }
        // One id space for the whole lesson: scenes, beats, elements, blocks. Ops and the
        // live pointer address things by these ids.
        let mut ids = BTreeSet::new();
        let scene_ids: BTreeSet<&str> = self.scenes.iter().map(|s| s.id.as_str()).collect();
        for (n, scene) in self.scenes.iter().enumerate() {
            let at = format!("Scene {} ({})", n + 1, scene.id);
            check_id(&format!("Scene {}", n + 1), &scene.id)?;
            if !ids.insert(scene.id.as_str()) {
                return Err(bad(&at, "the id is used twice."));
            }
            scene.validate(&at, &mut ids, &scene_ids)?;
        }
        Ok(())
    }
}

impl Scene {
    fn validate<'a>(
        &'a self,
        at: &str,
        ids: &mut BTreeSet<&'a str>,
        scene_ids: &BTreeSet<&str>,
    ) -> Result<(), DeckError> {
        check_len(&format!("{at}: the title"), &self.title, MAX_TITLE_CHARS)?;
        check_len(&format!("{at}: the notes"), &self.notes, MAX_TEXT_CHARS)?;
        match &self.stage {
            Stage::Flat { background } => match background {
                Some(Background::Color { color }) if !is_hex_color(color) => {
                    return Err(bad(at, "the background colour must look like #1A2B3C."))
                }
                Some(Background::Picture { asset_ref, .. })
                    if !asset_ref.is_empty() && !is_asset_ref(asset_ref) =>
                {
                    return Err(bad(
                        at,
                        "the background picture must be one of your uploaded pictures.",
                    ))
                }
                _ => {}
            },
            stage => {
                let kit = stage.kit_ref().unwrap_or_default();
                if !is_kit_ref(kit) {
                    return Err(bad(
                        at,
                        "the stage must name a scene kit like kit:forklift-bay.",
                    ));
                }
                if let Some(a) = stage.ambience() {
                    if !is_ambience_ref(a) {
                        return Err(bad(
                            at,
                            "ambience must be an uploaded sound or a built-in sound:<name>.",
                        ));
                    }
                }
            }
        }
        if let Some(panel) = &self.panel {
            if panel.blocks.len() > MAX_BLOCKS_PER_SLIDE {
                return Err(bad(
                    at,
                    &format!("the panel has more than {MAX_BLOCKS_PER_SLIDE} items."),
                ));
            }
            for block in &panel.blocks {
                check_id(&format!("{at}: a panel item"), block.id())?;
                if !ids.insert(block.id()) {
                    return Err(bad(at, &format!("id {:?} is used twice.", block.id())));
                }
                validate_block(at, block)?;
            }
        }
        let flat = matches!(self.stage, Stage::Flat { .. });
        if self.elements.len() > MAX_ELEMENTS {
            return Err(bad(
                at,
                &format!("a scene can have at most {MAX_ELEMENTS} elements."),
            ));
        }
        if flat && !self.elements.is_empty() {
            return Err(bad(
                at,
                "a flat scene has no anchors, so it can't hold elements. Use a scene kit.",
            ));
        }
        let mut element_ids = BTreeMap::new();
        for el in &self.elements {
            check_id(&format!("{at}: an element"), el.id())?;
            check_id(&format!("{at}: element {} anchor", el.id()), el.anchor())?;
            if !ids.insert(el.id()) {
                return Err(bad(at, &format!("id {:?} is used twice.", el.id())));
            }
            element_ids.insert(el.id(), el);
            match el {
                Element::Hotspot { label, detail, .. } => {
                    check_len(&format!("{at}: a hotspot label"), label, MAX_TITLE_CHARS)?;
                    check_len(&format!("{at}: a hotspot detail"), detail, MAX_TEXT_CHARS)?;
                }
                Element::Label { text, .. } => {
                    check_len(&format!("{at}: a label"), text, MAX_TITLE_CHARS)?
                }
                Element::Callout { text, .. } => {
                    check_len(&format!("{at}: a callout"), text, MAX_TEXT_CHARS)?
                }
            }
        }
        if self.beats.is_empty() {
            return Err(bad(at, "a scene needs at least one beat."));
        }
        if self.beats.len() > MAX_BEATS {
            return Err(bad(
                at,
                &format!("a scene can have at most {MAX_BEATS} beats."),
            ));
        }
        let mut seen_beats: BTreeMap<&str, Option<&Interaction>> = BTreeMap::new();
        for (i, beat) in self.beats.iter().enumerate() {
            let bat = format!("{at}, beat {}", i + 1);
            check_id(&bat, &beat.id)?;
            if !ids.insert(beat.id.as_str()) {
                return Err(bad(&bat, &format!("id {:?} is used twice.", beat.id)));
            }
            if let Some(c) = &beat.camera {
                check_id(&format!("{bat}: camera"), c)?;
                if flat {
                    return Err(bad(&bat, "a flat scene has no camera framings."));
                }
            }
            for id in beat.show.iter().chain(&beat.hide) {
                if !element_ids.contains_key(id.as_str()) {
                    return Err(bad(
                        &bat,
                        &format!("{id:?} isn't an element of this scene."),
                    ));
                }
            }
            if let Some(n) = &beat.narration {
                check_len(
                    &format!("{bat}: the narration script"),
                    &n.script,
                    MAX_SCRIPT_CHARS,
                )?;
                if !n.voice.is_empty() && !crate::voices::is_known_voice(&n.voice) {
                    return Err(bad(
                        &bat,
                        &format!("{:?} isn't one of the narration voices.", n.voice),
                    ));
                }
            }
            if let Some(s) = beat.auto_advance_s {
                if s == 0 || s > MAX_AUTO_ADVANCE_S {
                    return Err(bad(
                        &bat,
                        &format!("auto-advance must be 1 to {MAX_AUTO_ADVANCE_S} seconds."),
                    ));
                }
            }
            if let Some(ix) = &beat.interaction {
                validate_interaction(&bat, ix, &element_ids, ids)?;
            }
            if let Some(r) = &beat.reveal {
                match seen_beats.get(r.as_str()) {
                    Some(Some(Interaction::Vote { .. })) | Some(None) | None => {
                        return Err(bad(
                            &bat,
                            "reveal must name an earlier beat with a hunt, sequence or inspection.",
                        ));
                    }
                    Some(Some(_)) => {}
                }
            }
            seen_beats.insert(beat.id.as_str(), beat.interaction.as_ref());
        }
        if self.next.len() > MAX_NEXT_RULES {
            return Err(bad(
                at,
                &format!("a scene can have at most {MAX_NEXT_RULES} branch rules."),
            ));
        }
        for rule in &self.next {
            if !scene_ids.contains(rule.goto.as_str()) {
                return Err(bad(
                    at,
                    &format!("branch goes to {:?}, which isn't a scene.", rule.goto),
                ));
            }
            let Some(Some(ix)) = seen_beats.get(rule.when.beat.as_str()) else {
                return Err(bad(
                    at,
                    "a branch must name a beat of this scene that has an interaction.",
                ));
            };
            let ok = match ix {
                Interaction::Vote { options, .. } => {
                    options.iter().any(|o| o.id == rule.when.result)
                }
                _ => matches!(rule.when.result.as_str(), "passed" | "missed"),
            };
            if !ok {
                return Err(bad(
                    at,
                    &format!(
                        "branch result {:?} can't happen for that beat.",
                        rule.when.result
                    ),
                ));
            }
        }
        Ok(())
    }
}

fn validate_interaction<'a>(
    at: &str,
    ix: &'a Interaction,
    elements: &BTreeMap<&str, &Element>,
    ids: &mut BTreeSet<&'a str>,
) -> Result<(), DeckError> {
    let check_time = |t: &Option<u32>| match t {
        Some(s) if *s == 0 || *s > MAX_TIME_LIMIT_S => Err(bad(
            at,
            &format!("a time limit must be 1 to {MAX_TIME_LIMIT_S} seconds."),
        )),
        _ => Ok(()),
    };
    let check_xp = |xp: u32| {
        if xp > MAX_INTERACTION_XP {
            Err(bad(
                at,
                &format!("an interaction is worth at most {MAX_INTERACTION_XP} XP."),
            ))
        } else {
            Ok(())
        }
    };
    let known = |list: &[String], what: &str| -> Result<(), DeckError> {
        let mut seen = BTreeSet::new();
        for id in list {
            if !elements.contains_key(id.as_str()) {
                return Err(bad(
                    at,
                    &format!("{what} {id:?} isn't an element of this scene."),
                ));
            }
            if !seen.insert(id) {
                return Err(bad(at, &format!("{what} {id:?} is listed twice.")));
            }
        }
        Ok(())
    };
    match ix {
        Interaction::Hunt {
            prompt,
            targets,
            decoys,
            time_limit_s,
            xp,
        } => {
            check_len(&format!("{at}: the prompt"), prompt, MAX_TITLE_CHARS)?;
            if targets.len() > MAX_TARGETS || decoys.len() > MAX_TARGETS {
                return Err(bad(
                    at,
                    &format!("a hunt has at most {MAX_TARGETS} targets and decoys."),
                ));
            }
            known(targets, "target")?;
            known(decoys, "decoy")?;
            if targets.iter().any(|t| decoys.contains(t)) {
                return Err(bad(at, "an element can't be both a target and a decoy."));
            }
            check_time(time_limit_s)?;
            check_xp(*xp)
        }
        Interaction::Sequence {
            prompt,
            steps,
            time_limit_s,
            xp,
        } => {
            check_len(&format!("{at}: the prompt"), prompt, MAX_TITLE_CHARS)?;
            if steps.len() < 2 || steps.len() > crate::MAX_BULLETS {
                return Err(bad(
                    at,
                    &format!("a sequence has 2 to {} steps.", crate::MAX_BULLETS),
                ));
            }
            for s in steps {
                check_id(&format!("{at}: a step"), &s.id)?;
                if !ids.insert(s.id.as_str()) {
                    return Err(bad(at, &format!("id {:?} is used twice.", s.id)));
                }
                check_len(&format!("{at}: a step"), &s.text, MAX_TITLE_CHARS)?;
            }
            check_time(time_limit_s)?;
            check_xp(*xp)
        }
        Interaction::Inspect {
            prompt,
            hotspots,
            xp,
        } => {
            check_len(&format!("{at}: the prompt"), prompt, MAX_TITLE_CHARS)?;
            if hotspots.is_empty() {
                return Err(bad(at, "an inspection needs at least one hotspot."));
            }
            known(hotspots, "hotspot")?;
            if hotspots
                .iter()
                .any(|h| !matches!(elements.get(h.as_str()), Some(Element::Hotspot { .. })))
            {
                return Err(bad(at, "an inspection lists hotspots only."));
            }
            check_xp(*xp)
        }
        Interaction::Vote {
            prompt,
            options,
            time_limit_s,
        } => {
            check_len(&format!("{at}: the prompt"), prompt, MAX_TITLE_CHARS)?;
            if options.len() < 2 || options.len() > crate::MAX_CHOICES {
                return Err(bad(
                    at,
                    &format!("a vote has 2 to {} options.", crate::MAX_CHOICES),
                ));
            }
            let mut seen = BTreeSet::new();
            for o in options {
                check_id(&format!("{at}: an option"), &o.id)?;
                if !seen.insert(o.id.as_str()) {
                    return Err(bad(at, &format!("option id {:?} is used twice.", o.id)));
                }
                check_len(&format!("{at}: an option"), &o.text, MAX_TITLE_CHARS)?;
            }
            check_time(time_limit_s)
        }
    }
}

// ---------------------------------------------------------------- kits and learners

/// Problems a lesson has against the kits it uses: unknown kits, anchors or cameras.
/// Empty means every reference resolves. `kits` maps `kit:<slug>` to the kit.
pub fn check_against_kits(lesson: &Lesson, kits: &BTreeMap<String, SceneKit>) -> Vec<String> {
    let mut problems = Vec::new();
    for scene in &lesson.scenes {
        let Some(kit_ref) = scene.stage.kit_ref() else {
            continue;
        };
        let Some(kit) = kits.get(kit_ref) else {
            problems.push(format!(
                "Scene {}: kit {kit_ref} isn't available.",
                scene.id
            ));
            continue;
        };
        let expected = match scene.stage {
            Stage::Layered { .. } => KitKind::Layered,
            Stage::Panorama { .. } => KitKind::Panorama,
            Stage::Video { .. } => KitKind::Video,
            Stage::Flat { .. } => continue,
        };
        if kit.kind != expected {
            problems.push(format!(
                "Scene {}: kit {kit_ref} is a {:?} kit, not {:?}.",
                scene.id, kit.kind, expected
            ));
        }
        for el in &scene.elements {
            if kit.anchor(el.anchor()).is_none() {
                problems.push(format!(
                    "Scene {}: element {} uses anchor {:?}, which {kit_ref} doesn't have.",
                    scene.id,
                    el.id(),
                    el.anchor()
                ));
            }
        }
        for beat in &scene.beats {
            if let Some(c) = &beat.camera {
                if kit.camera(c).is_none() {
                    problems.push(format!(
                        "Scene {}: beat {} uses camera {c:?}, which {kit_ref} doesn't have.",
                        scene.id, beat.id
                    ));
                }
            }
        }
    }
    problems
}

/// The lesson as a learner's device receives it. Answer keys stay on the server:
/// hunt targets and the elements they point at, sequence order, question answers,
/// presenter notes and hidden scenes. Mentions of the removed elements go from every beat,
/// so the copy is still a valid lesson; the server's reveal sends those elements, and the
/// device shows them from the reveal beat on.
pub fn learner_lesson(lesson: &Lesson) -> Lesson {
    let mut out = lesson.clone();
    out.scenes.retain(|s| !s.hidden);
    for scene in &mut out.scenes {
        scene.notes.clear();
        let secret: BTreeSet<String> = scene.hunt_targets().into_iter().map(String::from).collect();
        scene.elements.retain(|e| !secret.contains(e.id()));
        for beat in &mut scene.beats {
            beat.show.retain(|id| !secret.contains(id));
            beat.hide.retain(|id| !secret.contains(id));
            match &mut beat.interaction {
                Some(Interaction::Hunt { targets, .. }) => targets.clear(),
                Some(Interaction::Sequence { steps, .. }) => grade::shuffle(steps),
                _ => {}
            }
        }
        if let Some(panel) = &mut scene.panel {
            for block in &mut panel.blocks {
                if let Block::Question {
                    correct, explain, ..
                } = block
                {
                    correct.clear();
                    explain.clear();
                }
            }
        }
    }
    out
}

/// [`learner_lesson`] for JSON text.
pub fn learner_lesson_json(json: &str) -> Result<String, DeckError> {
    to_json(&learner_lesson(&parse_lesson(json)?))
}

/// [`check_against_kits`] over JSON text: the lesson and a JSON array of kits.
pub fn check_against_kits_json(lesson: &str, kits: &str) -> Result<String, DeckError> {
    let lesson = parse_lesson(lesson)?;
    let raw: Vec<serde_json::Value> = serde_json::from_str(kits)
        .map_err(|e| DeckError::Malformed(format!("The kits are wrong: {e}")))?;
    let mut map = BTreeMap::new();
    for v in raw {
        let kit = parse_kit(&v.to_string())?;
        map.insert(format!("kit:{}", kit.slug), kit);
    }
    to_json(&check_against_kits(&lesson, &map))
}
