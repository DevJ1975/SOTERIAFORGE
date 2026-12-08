//! The one edit API. The Mac studio and Claude (through the Forge MCP) both send lists of
//! these operations; the server applies them to the draft in one step, and the Mac applies
//! the same code locally so edits show at once.
//!
//! Operations address things by id, never by position, so two editors working on
//! different scenes don't collide. A list is all or nothing: if any op fails, or the result
//! breaks a rule, nothing changes and the error names the op.
//!
//! Conflicts: the server keeps which scenes each revision changed. Ops based on an older
//! revision are applied on top when they change none of the scenes changed since; otherwise
//! the server answers 409 and the client re-reads.

use std::collections::BTreeSet;

use serde::{Deserialize, Serialize};

use super::{
    parse_lesson, to_json, Beat, Element, Interaction, Lesson, NextRule, Panel, Scene, Stage,
};
use crate::{DeckError, Transition};

pub const MAX_OPS: usize = 200;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "op", rename_all = "snake_case", deny_unknown_fields)]
pub enum Op {
    /// Insert a scene after `after` (a scene id), or at the end.
    AddScene {
        scene: Scene,
        #[serde(default)]
        after: Option<String>,
    },
    /// Change some fields of a scene. Fields left out stay as they are.
    UpdateScene {
        id: String,
        #[serde(default)]
        title: Option<String>,
        #[serde(default)]
        stage: Option<Stage>,
        #[serde(default)]
        panel: Option<Option<Panel>>,
        #[serde(default)]
        notes: Option<String>,
        #[serde(default)]
        hidden: Option<bool>,
        #[serde(default)]
        transition: Option<Transition>,
        #[serde(default)]
        next: Option<Vec<NextRule>>,
    },
    RemoveScene {
        id: String,
    },
    /// Move a scene after `after`, or to the start.
    MoveScene {
        id: String,
        #[serde(default)]
        after: Option<String>,
    },
    AddElement {
        scene: String,
        element: Element,
    },
    /// Replace an element (same id).
    UpdateElement {
        element: Element,
    },
    /// Remove an element and every mention of it in beats.
    RemoveElement {
        id: String,
    },
    /// Insert a beat after `after` (a beat id in the same scene), or at the end.
    AddBeat {
        scene: String,
        beat: Beat,
        #[serde(default)]
        after: Option<String>,
    },
    /// Replace a beat (same id).
    UpdateBeat {
        beat: Beat,
    },
    RemoveBeat {
        id: String,
    },
    /// Move a beat within its scene after `after`, or to the start.
    MoveBeat {
        id: String,
        #[serde(default)]
        after: Option<String>,
    },
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct OpsResult {
    pub lesson: Lesson,
    /// Scenes added, changed, moved or removed, in lesson order then removed ones.
    pub changed_scene_ids: Vec<String>,
}

fn fail(n: usize, why: impl std::fmt::Display) -> DeckError {
    DeckError::Invalid(format!("Edit {}: {why}", n + 1))
}

fn scene_ix(lesson: &Lesson, id: &str) -> Option<usize> {
    lesson.scenes.iter().position(|s| s.id == id)
}

fn scene_of_element(lesson: &Lesson, id: &str) -> Option<usize> {
    lesson.scenes.iter().position(|s| s.element(id).is_some())
}

fn scene_of_beat(lesson: &Lesson, id: &str) -> Option<usize> {
    lesson.scenes.iter().position(|s| s.beat(id).is_some())
}

/// Apply `ops` to `lesson`, all or nothing, and validate the result.
pub fn apply_ops(lesson: &Lesson, ops: &[Op]) -> Result<OpsResult, DeckError> {
    if ops.len() > MAX_OPS {
        return Err(DeckError::Invalid(format!(
            "At most {MAX_OPS} edits at once."
        )));
    }
    let mut out = lesson.clone();
    let mut changed = BTreeSet::new();
    for (n, op) in ops.iter().enumerate() {
        apply_one(&mut out, op, n, &mut changed)?;
    }
    out.validate()?;
    let mut ordered: Vec<String> = out
        .scenes
        .iter()
        .filter(|s| changed.contains(&s.id))
        .map(|s| s.id.clone())
        .collect();
    for id in &changed {
        if !ordered.contains(id) {
            ordered.push(id.clone());
        }
    }
    Ok(OpsResult {
        lesson: out,
        changed_scene_ids: ordered,
    })
}

fn insert_at<T>(list: &mut Vec<T>, item: T, after: Option<usize>, at_end: bool) {
    match after {
        Some(i) => list.insert(i + 1, item),
        None if at_end => list.push(item),
        None => list.insert(0, item),
    }
}

fn apply_one(
    l: &mut Lesson,
    op: &Op,
    n: usize,
    changed: &mut BTreeSet<String>,
) -> Result<(), DeckError> {
    match op {
        Op::AddScene { scene, after } => {
            if scene_ix(l, &scene.id).is_some() {
                return Err(fail(n, format!("scene {:?} already exists.", scene.id)));
            }
            let pos = after
                .as_deref()
                .map(|a| scene_ix(l, a).ok_or_else(|| fail(n, format!("no scene {a:?}."))))
                .transpose()?;
            changed.insert(scene.id.clone());
            insert_at(&mut l.scenes, scene.clone(), pos, true);
        }
        Op::UpdateScene {
            id,
            title,
            stage,
            panel,
            notes,
            hidden,
            transition,
            next,
        } => {
            let i = scene_ix(l, id).ok_or_else(|| fail(n, format!("no scene {id:?}.")))?;
            let s = &mut l.scenes[i];
            if let Some(v) = title {
                s.title.clone_from(v);
            }
            if let Some(v) = stage {
                s.stage = v.clone();
            }
            if let Some(v) = panel {
                s.panel.clone_from(v);
            }
            if let Some(v) = notes {
                s.notes.clone_from(v);
            }
            if let Some(v) = hidden {
                s.hidden = *v;
            }
            if let Some(v) = transition {
                s.transition = *v;
            }
            if let Some(v) = next {
                s.next.clone_from(v);
            }
            changed.insert(id.clone());
        }
        Op::RemoveScene { id } => {
            let i = scene_ix(l, id).ok_or_else(|| fail(n, format!("no scene {id:?}.")))?;
            l.scenes.remove(i);
            // Branches into the removed scene go too.
            for s in &mut l.scenes {
                let before = s.next.len();
                s.next.retain(|r| r.goto != *id);
                if s.next.len() != before {
                    changed.insert(s.id.clone());
                }
            }
            changed.insert(id.clone());
        }
        Op::MoveScene { id, after } => {
            let i = scene_ix(l, id).ok_or_else(|| fail(n, format!("no scene {id:?}.")))?;
            let scene = l.scenes.remove(i);
            let pos = after
                .as_deref()
                .map(|a| scene_ix(l, a).ok_or_else(|| fail(n, format!("no scene {a:?}."))))
                .transpose()?;
            insert_at(&mut l.scenes, scene, pos, false);
            changed.insert(id.clone());
        }
        Op::AddElement { scene, element } => {
            let i = scene_ix(l, scene).ok_or_else(|| fail(n, format!("no scene {scene:?}.")))?;
            l.scenes[i].elements.push(element.clone());
            changed.insert(scene.clone());
        }
        Op::UpdateElement { element } => {
            let id = element.id();
            let i =
                scene_of_element(l, id).ok_or_else(|| fail(n, format!("no element {id:?}.")))?;
            let s = &mut l.scenes[i];
            if let Some(e) = s.elements.iter_mut().find(|e| e.id() == id) {
                *e = element.clone();
            }
            changed.insert(s.id.clone());
        }
        Op::RemoveElement { id } => {
            let i =
                scene_of_element(l, id).ok_or_else(|| fail(n, format!("no element {id:?}.")))?;
            let s = &mut l.scenes[i];
            s.elements.retain(|e| e.id() != id);
            for b in &mut s.beats {
                b.show.retain(|x| x != id);
                b.hide.retain(|x| x != id);
                match &mut b.interaction {
                    Some(Interaction::Hunt {
                        targets, decoys, ..
                    }) => {
                        targets.retain(|x| x != id);
                        decoys.retain(|x| x != id);
                    }
                    Some(Interaction::Inspect { hotspots, .. }) => hotspots.retain(|x| x != id),
                    _ => {}
                }
            }
            changed.insert(s.id.clone());
        }
        Op::AddBeat { scene, beat, after } => {
            let i = scene_ix(l, scene).ok_or_else(|| fail(n, format!("no scene {scene:?}.")))?;
            let s = &mut l.scenes[i];
            let pos = after
                .as_deref()
                .map(|a| {
                    s.beats
                        .iter()
                        .position(|b| b.id == a)
                        .ok_or_else(|| fail(n, format!("no beat {a:?} in scene {scene:?}.")))
                })
                .transpose()?;
            insert_at(&mut s.beats, beat.clone(), pos, true);
            changed.insert(scene.clone());
        }
        Op::UpdateBeat { beat } => {
            let i = scene_of_beat(l, &beat.id)
                .ok_or_else(|| fail(n, format!("no beat {:?}.", beat.id)))?;
            let s = &mut l.scenes[i];
            if let Some(b) = s.beats.iter_mut().find(|b| b.id == beat.id) {
                *b = beat.clone();
            }
            changed.insert(s.id.clone());
        }
        Op::RemoveBeat { id } => {
            let i = scene_of_beat(l, id).ok_or_else(|| fail(n, format!("no beat {id:?}.")))?;
            let s = &mut l.scenes[i];
            s.beats.retain(|b| b.id != *id);
            s.next.retain(|r| r.when.beat != *id);
            for b in &mut s.beats {
                if b.reveal.as_deref() == Some(id) {
                    b.reveal = None;
                }
            }
            changed.insert(s.id.clone());
        }
        Op::MoveBeat { id, after } => {
            let i = scene_of_beat(l, id).ok_or_else(|| fail(n, format!("no beat {id:?}.")))?;
            let s = &mut l.scenes[i];
            let from = s.beats.iter().position(|b| b.id == *id).unwrap_or(0);
            let beat = s.beats.remove(from);
            let pos = after
                .as_deref()
                .map(|a| {
                    s.beats
                        .iter()
                        .position(|b| b.id == a)
                        .ok_or_else(|| fail(n, format!("no beat {a:?} in that scene.")))
                })
                .transpose()?;
            insert_at(&mut s.beats, beat, pos, false);
            changed.insert(s.id.clone());
        }
    }
    Ok(())
}

/// The ids an op list addresses directly (scenes, elements, beats), without applying it.
pub fn touched(ops: &[Op]) -> BTreeSet<String> {
    let mut ids = BTreeSet::new();
    for op in ops {
        match op {
            Op::AddScene { scene, .. } => ids.insert(scene.id.clone()),
            Op::UpdateScene { id, .. }
            | Op::RemoveScene { id }
            | Op::MoveScene { id, .. }
            | Op::RemoveElement { id }
            | Op::RemoveBeat { id }
            | Op::MoveBeat { id, .. } => ids.insert(id.clone()),
            Op::AddElement { scene, element } => {
                ids.insert(scene.clone());
                ids.insert(element.id().to_string())
            }
            Op::UpdateElement { element } => ids.insert(element.id().to_string()),
            Op::AddBeat { scene, beat, .. } => {
                ids.insert(scene.clone());
                ids.insert(beat.id.clone())
            }
            Op::UpdateBeat { beat } => ids.insert(beat.id.clone()),
        };
    }
    ids
}

/// [`apply_ops`] over JSON text: the lesson and a JSON array of ops.
pub fn apply_ops_json(lesson: &str, ops: &str) -> Result<String, DeckError> {
    let lesson = parse_lesson(lesson)?;
    let ops: Vec<Op> = serde_json::from_str(ops)
        .map_err(|e| DeckError::Malformed(format!("The edits are wrong: {e}")))?;
    to_json(&apply_ops(&lesson, &ops)?)
}
