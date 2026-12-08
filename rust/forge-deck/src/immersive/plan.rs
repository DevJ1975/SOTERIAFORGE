//! The beat plan: what is on screen at one beat of one scene.
//!
//! Renderers (SwiftUI on Mac, iPhone and iPad; Angular on the web) draw a plan and nothing
//! else, so they cannot disagree about which elements are visible or where the camera is.
//! Animation is the renderer's job: a plan says where things end up, and `move` says how
//! the camera gets there.

use std::collections::BTreeSet;

use serde::Serialize;

use super::kit::WIDE_CAMERA;
use super::{
    parse_lesson, to_json, Dock, Element, Emphasis, Interaction, Lesson, Move, Panel, Stage,
};
use crate::{DeckError, Narration, Transition};

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct BeatPlan {
    pub scene_id: String,
    pub scene_title: String,
    pub beat_id: String,
    /// 0-based.
    pub beat_index: usize,
    pub beat_count: usize,
    pub stage: Stage,
    /// The camera framing to end on; `None` on a flat stage.
    pub camera: Option<String>,
    pub r#move: Move,
    /// Only on a scene's first beat: how the scene comes in.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub transition: Option<Transition>,
    /// Elements on screen after this beat, in the scene's order.
    pub visible: Vec<Element>,
    /// Elements this beat brought in, to draw attention to.
    pub emphasized: Vec<String>,
    pub emphasis: Emphasis,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub narration: Option<Narration>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub interaction: Option<Interaction>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub reveal: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub panel: Option<Panel>,
    pub panel_dock: Option<Dock>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub auto_advance_s: Option<u32>,
    /// The visible elements as text, for screen readers and the list form.
    pub list_fallback: Vec<String>,
}

/// The plan for beat `beat_index` (0-based) of scene `scene_id`.
pub fn plan(lesson: &Lesson, scene_id: &str, beat_index: usize) -> Result<BeatPlan, DeckError> {
    let scene = lesson
        .scene(scene_id)
        .ok_or_else(|| DeckError::Invalid(format!("No scene {scene_id:?}.")))?;
    let beat = scene.beats.get(beat_index).ok_or_else(|| {
        DeckError::Invalid(format!(
            "Scene {scene_id:?} has {} beats; there is no beat {}.",
            scene.beats.len(),
            beat_index + 1
        ))
    })?;
    let flat = matches!(scene.stage, Stage::Flat { .. });
    let mut shown: BTreeSet<&str> = BTreeSet::new();
    let mut camera = (!flat).then(|| WIDE_CAMERA.to_string());
    for b in &scene.beats[..=beat_index] {
        for id in &b.hide {
            shown.remove(id.as_str());
        }
        for id in &b.show {
            shown.insert(id.as_str());
        }
        if let Some(c) = &b.camera {
            camera = Some(c.clone());
        }
    }
    let visible: Vec<Element> = scene
        .elements
        .iter()
        .filter(|e| shown.contains(e.id()))
        .cloned()
        .collect();
    let emphasized = if beat.emphasis == Emphasis::None {
        Vec::new()
    } else {
        beat.show
            .iter()
            .filter(|id| scene.element(id).is_some())
            .cloned()
            .collect()
    };
    Ok(BeatPlan {
        scene_id: scene.id.clone(),
        scene_title: scene.title.clone(),
        beat_id: beat.id.clone(),
        beat_index,
        beat_count: scene.beats.len(),
        stage: scene.stage.clone(),
        camera,
        r#move: beat.r#move,
        transition: (beat_index == 0).then_some(scene.transition),
        list_fallback: visible.iter().map(Element::text).collect(),
        visible,
        emphasized,
        emphasis: beat.emphasis,
        narration: beat.narration.clone(),
        interaction: beat.interaction.clone(),
        reveal: beat.reveal.clone(),
        panel_dock: scene.panel.as_ref().map(|p| p.dock),
        panel: scene.panel.clone(),
        auto_advance_s: beat.auto_advance_s,
    })
}

/// [`plan`] over JSON text.
pub fn plan_json(lesson: &str, scene_id: &str, beat_index: usize) -> Result<String, DeckError> {
    to_json(&plan(&parse_lesson(lesson)?, scene_id, beat_index)?)
}
