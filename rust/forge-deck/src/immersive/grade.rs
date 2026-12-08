//! Grading interactions. The server runs these; learners never hold the keys.

use std::collections::BTreeSet;

use serde::{Deserialize, Serialize};

use super::{
    parse_kit, parse_lesson, to_json, Interaction, KitKind, Lesson, Scene, SceneKit, Step,
};
use crate::DeckError;

/// How far outside an anchor's region a tap still counts, in thousandths of the canvas.
pub const TAP_SLACK: u32 = 30;
/// Taps accepted per hunt attempt; more is button-mashing.
pub const MAX_TAPS: usize = 60;

/// A tap on the scene canvas, in thousandths (see [`super::kit`]).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Tap {
    pub x: u32,
    pub y: u32,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct HuntGrade {
    pub passed: bool,
    /// Targets hit, in the lesson's order.
    pub found: Vec<String>,
    /// Targets not hit: sent at reveal.
    pub missed: Vec<String>,
    /// Taps that hit no target.
    pub wrong_taps: usize,
    /// XP for a pass, scaled down by misses (never below zero).
    pub xp: u32,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SequenceGrade {
    pub passed: bool,
    /// Steps in the right place.
    pub in_place: usize,
    pub correct_order: Vec<String>,
    pub xp: u32,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct InteractionResult {
    pub passed: bool,
    pub xp: u32,
}

fn find_beat<'a>(
    lesson: &'a Lesson,
    beat_id: &str,
) -> Result<(&'a Scene, &'a Interaction), DeckError> {
    lesson
        .scenes
        .iter()
        .filter(|s| !s.hidden)
        .find_map(|s| {
            s.beat(beat_id)
                .and_then(|b| b.interaction.as_ref())
                .map(|ix| (s, ix))
        })
        .ok_or_else(|| DeckError::Invalid(format!("No interaction at beat {beat_id:?}.")))
}

/// Grade a hazard hunt. A pass is every target found with no more wrong taps than
/// targets. XP drops by a share for each miss or extra wrong tap.
pub fn grade_hunt(
    lesson: &Lesson,
    kit: &SceneKit,
    beat_id: &str,
    taps: &[Tap],
) -> Result<HuntGrade, DeckError> {
    let (scene, ix) = find_beat(lesson, beat_id)?;
    let Interaction::Hunt { targets, xp, .. } = ix else {
        return Err(DeckError::Invalid(format!(
            "Beat {beat_id:?} isn't a hunt."
        )));
    };
    if scene.stage.kit_ref() != Some(format!("kit:{}", kit.slug).as_str()) {
        return Err(DeckError::Invalid(
            "That kit isn't this scene's kit.".into(),
        ));
    }
    if taps.len() > MAX_TAPS {
        return Err(DeckError::Invalid(format!(
            "At most {MAX_TAPS} taps per hunt."
        )));
    }
    if taps.iter().any(|t| t.x > 1000 || t.y > 1000) {
        return Err(DeckError::Invalid("A tap lies outside the scene.".into()));
    }
    let wraps = kit.kind == KitKind::Panorama;
    let regions: Vec<(&str, _)> = targets
        .iter()
        .filter_map(|t| {
            let anchor = scene.element(t)?.anchor();
            Some((t.as_str(), kit.anchor(anchor)?.region))
        })
        .collect();
    let mut found = BTreeSet::new();
    let mut wrong: usize = 0;
    for tap in taps {
        let hit = regions
            .iter()
            .find(|(_, r)| r.contains(tap.x, tap.y, TAP_SLACK, wraps));
        match hit {
            Some((id, _)) => {
                found.insert(*id);
            }
            None => wrong += 1,
        }
    }
    let found_list: Vec<String> = targets
        .iter()
        .filter(|t| found.contains(t.as_str()))
        .cloned()
        .collect();
    let missed: Vec<String> = targets
        .iter()
        .filter(|t| !found.contains(t.as_str()))
        .cloned()
        .collect();
    let extra_wrong = wrong.saturating_sub(targets.len());
    let passed = missed.is_empty() && extra_wrong == 0;
    let total = targets.len().max(1);
    let penalties = missed.len() + extra_wrong;
    let earned = (*xp as usize * total.saturating_sub(penalties.min(total))) / total;
    Ok(HuntGrade {
        passed,
        found: found_list,
        missed,
        wrong_taps: wrong,
        xp: u32::try_from(earned).unwrap_or(0),
    })
}

/// Grade a sequence: `order` is the learner's step ids, first to last.
pub fn grade_sequence(
    lesson: &Lesson,
    beat_id: &str,
    order: &[String],
) -> Result<SequenceGrade, DeckError> {
    let (_, ix) = find_beat(lesson, beat_id)?;
    let Interaction::Sequence { steps, xp, .. } = ix else {
        return Err(DeckError::Invalid(format!(
            "Beat {beat_id:?} isn't a sequence."
        )));
    };
    let right: Vec<String> = steps.iter().map(|s| s.id.clone()).collect();
    let given: BTreeSet<&String> = order.iter().collect();
    if order.len() != right.len()
        || given.len() != right.len()
        || right.iter().any(|r| !given.contains(r))
    {
        return Err(DeckError::Invalid(
            "The answer must list every step once.".into(),
        ));
    }
    let in_place = right.iter().zip(order).filter(|(a, b)| a == b).count();
    let passed = in_place == right.len();
    Ok(SequenceGrade {
        passed,
        in_place,
        correct_order: right,
        xp: if passed { *xp } else { 0 },
    })
}

/// Grade an inspection: passed once every listed hotspot was opened.
pub fn grade_inspect(
    lesson: &Lesson,
    beat_id: &str,
    opened: &[String],
) -> Result<InteractionResult, DeckError> {
    let (_, ix) = find_beat(lesson, beat_id)?;
    let Interaction::Inspect { hotspots, xp, .. } = ix else {
        return Err(DeckError::Invalid(format!(
            "Beat {beat_id:?} isn't an inspection."
        )));
    };
    let opened: BTreeSet<&String> = opened.iter().collect();
    let passed = hotspots.iter().all(|h| opened.contains(h));
    Ok(InteractionResult {
        passed,
        xp: if passed { *xp } else { 0 },
    })
}

/// [`grade_hunt`] over JSON text: the lesson, its scene's kit, and taps `[{x, y}]`.
pub fn grade_hunt_json(
    lesson: &str,
    kit: &str,
    beat_id: &str,
    taps: &str,
) -> Result<String, DeckError> {
    let lesson = parse_lesson(lesson)?;
    let kit = parse_kit(kit)?;
    let taps: Vec<Tap> = serde_json::from_str(taps)
        .map_err(|e| DeckError::Malformed(format!("The taps are wrong: {e}")))?;
    to_json(&grade_hunt(&lesson, &kit, beat_id, &taps)?)
}

/// A fixed shuffle (no randomness in this crate): order by a hash of each id, and never
/// leave the steps in their original, correct order.
pub(crate) fn shuffle(steps: &mut [Step]) {
    let original: Vec<String> = steps.iter().map(|s| s.id.clone()).collect();
    steps.sort_by_key(|s| fnv(&s.id));
    if steps.len() > 1 && steps.iter().map(|s| &s.id).eq(original.iter()) {
        steps.rotate_left(1);
    }
}

fn fnv(text: &str) -> u64 {
    text.bytes().fold(0xcbf2_9ce4_8422_2325, |h, b| {
        (h ^ u64::from(b)).wrapping_mul(0x0100_0000_01b3)
    })
}
