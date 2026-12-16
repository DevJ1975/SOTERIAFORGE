//! Format 3: rulebooks for the reusable Forge game templates.
//!
//! One rulebook per Unity template (docs/forge-games-rules.md). Each one reads the same
//! kind of action log as the procedure and deduction formats, a list of `{t, step}`,
//! where `step` is a verb and its arguments joined by `:` (for example
//! `tag:pallets:blocks-exit`). The result is the same [`Outcome`] the server already
//! records, plus a [`GameResult`] with the per-item verdicts the debrief shows.
//!
//! Rules shared by every template (the Fable 5.2 review in the games plan):
//! - `score` is accuracy only, 0–100. Passing never depends on speed.
//! - A time bonus of at most 15 points is reported separately, only on a pass.
//! - A critical item (a call that gets someone hurt) answered wrong fails the run.
//! - The seed decides order, waves and starting conditions, so no two runs are the same
//!   and a learner can't memorise one. [`plan`] tells the game what the seed chose.

use std::collections::{BTreeMap, BTreeSet};

use serde::{Deserialize, Serialize};

use crate::{percent, Action, DeductionHit, Outcome, Rng, SimError, Violation, ViolationKind};
use crate::{MAX_ACTIONS, RULES_VERSION};

/// The scenario format these rulebooks use.
pub const GAME_FORMAT: u32 = 3;
/// The largest time bonus a run can earn, in score points.
pub const MAX_TIME_BONUS: u32 = 15;
/// Upper bound on items in any one game.
pub const MAX_ITEMS: usize = 200;
/// Hard hats a learner may wager on one Shift Call beat.
pub const MAX_WAGER: u32 = 3;

/// A game: shared settings plus one template's rules.
#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Game {
    pub id: String,
    /// Must equal [`GAME_FORMAT`].
    pub format: u32,
    /// Accuracy (0–100) needed to pass.
    pub pass_score: u32,
    /// At or under this the run earns the full time bonus; at twice it, none. 0: no bonus.
    #[serde(default)]
    pub par_time_ms: u64,
    /// A run that ends sooner than this can't have been played, so it fails.
    #[serde(default)]
    pub min_duration_ms: u64,
    pub game: Rules,
}

#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(tag = "template", rename_all = "snake_case")]
pub enum Rules {
    HazardHunt(Hunt),
    ConveyorSort(Conveyor),
    Switchboard(Switchboard),
    ShiftCall(ShiftCall),
    ProcedureBench(Bench),
}

impl Rules {
    pub fn template(&self) -> &'static str {
        match self {
            Rules::HazardHunt(_) => "hazard_hunt",
            Rules::ConveyorSort(_) => "conveyor_sort",
            Rules::Switchboard(_) => "switchboard",
            Rules::ShiftCall(_) => "shift_call",
            Rules::ProcedureBench(_) => "procedure_bench",
        }
    }
}

// ---------------------------------------------------------------- Hazard Hunt

/// Find the hazards in a scene with a limited roll of tags, and name why each one is a
/// hazard. Log: `tag:<spot>:<reason>`.
#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Hunt {
    pub spots: Vec<Spot>,
    /// Reasons the learner chooses from when tagging.
    pub reasons: Vec<String>,
    /// Tags on the roll. At least the number of hazards, at most the number of spots.
    pub tags: u32,
}

#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Spot {
    pub id: String,
    /// The reason that makes this spot a hazard; absent when it is fine as it is.
    #[serde(default)]
    pub reason: Option<String>,
    /// Leaving this hazard untagged fails the run.
    #[serde(default)]
    pub critical: bool,
}

// ---------------------------------------------------------------- Conveyor Sort

/// Items ride the belt in waves; send each to the right bin before it falls off the end.
/// One or two items may wait in the hold bay. Log: `sort:<item>:<bin>`, `hold:<item>`,
/// `miss:<item>` (fell off the end).
#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Conveyor {
    pub bins: Vec<String>,
    pub items: Vec<Item>,
    /// 1 to 5. The seed shuffles the items and deals them into this many waves.
    pub waves: u32,
    /// Hold bay size, 0 to 3.
    #[serde(default)]
    pub hold_slots: u32,
}

#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Item {
    pub id: String,
    /// The right bin (Conveyor Sort) or socket (Switchboard).
    pub to: String,
    /// Sent to the wrong place, the run fails. Missing it fails too.
    #[serde(default)]
    pub critical: bool,
}

// ---------------------------------------------------------------- Switchboard

/// Calls light up one at a time; patch each to the right socket before it drops.
/// Sockets stay open after use, so the last calls can't be answered by elimination.
/// Log: `patch:<call>:<socket>`, `drop:<call>`.
#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Switchboard {
    pub sockets: Vec<String>,
    pub calls: Vec<Item>,
}

// ---------------------------------------------------------------- Shift Call

/// Short beats of plant life. Hit STOP when you spot the problem, then make the call and
/// wager 1 to 3 hard hats on it. Log: `start:<beat>`, `stop:<beat>` (optional),
/// `answer:<beat>:<choice>:<hats>`.
///
/// A role-play episode ("Your Call") sets `ordered`: the beats then play in story order
/// (the file's order, with any beat moved after the beat it waits on) instead of the
/// seed's shuffle, and a beat with `after` only plays when its gate is met. The story
/// branches; the answer key doesn't: every live beat is still one scored call.
#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ShiftCall {
    pub beats: Vec<Beat>,
    /// Play the beats in story order, one at a time, and allow `after` gates.
    #[serde(default, skip_serializing_if = "is_false")]
    pub ordered: bool,
}

fn is_false(b: &bool) -> bool {
    !*b
}

/// When a beat in an ordered Shift Call plays: after `beat` has been answered, and, if
/// `choice` is set, only when the learner picked that choice there ("only if you let the
/// masons on"). A beat whose gate isn't met is skipped: not shown, not scored.
#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Gate {
    pub beat: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub choice: Option<String>,
}

#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Beat {
    pub id: String,
    pub choices: Vec<String>,
    pub correct: String,
    #[serde(default)]
    pub critical: bool,
    /// Milliseconds after `start` when the problem shows: STOP inside it earns a hat.
    #[serde(default)]
    pub stop_window: Option<[u64; 2]>,
    /// Ordered games only: the beat (and optionally the choice there) this one follows.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub after: Option<Gate>,
}

// ---------------------------------------------------------------- Procedure Bench

/// Do a procedure's steps in an order that respects what each depends on. Some runs
/// start as an inherited job: last shift did part of it and got one step wrong, which
/// the learner must flag before redoing it. Traps are the unsafe moves offered beside the
/// steps (a critical one fails the run). Conditions change which steps the job needs.
/// Log: `do:<step or trap>`, `flag:<step>`.
#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Bench {
    pub steps: Vec<BenchStep>,
    /// Starting conditions; the seed picks one, or a fresh job when this is empty.
    #[serde(default)]
    pub inherited: Vec<Inherited>,
    /// A critical step missed or done out of order caps the score here. Below passScore.
    pub critical_cap: u32,
    /// Unsafe moves offered beside the steps. Each one taken costs a point.
    #[serde(default)]
    pub traps: Vec<Trap>,
    /// What the learner finds on the job (an unlisted feed, a charged accumulator). The
    /// seed picks one; steps with `onlyWhen` are needed only under their condition.
    #[serde(default)]
    pub conditions: Vec<Condition>,
}

#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Trap {
    pub id: String,
    /// Taking it fails the run.
    #[serde(default)]
    pub critical: bool,
}

#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Condition {
    pub id: String,
    /// How likely against the others, 1 to 1000.
    #[serde(default = "one")]
    pub weight: u32,
}

fn one() -> u32 {
    1
}

#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct BenchStep {
    pub id: String,
    #[serde(default)]
    pub after: Vec<String>,
    #[serde(default)]
    pub critical: bool,
    /// Needed only when the seed picks this condition; otherwise out of play.
    #[serde(default)]
    pub only_when: Option<String>,
}

#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Inherited {
    pub id: String,
    /// Steps last shift did properly.
    pub done: Vec<String>,
    /// The step last shift did wrong. It counts as not done until flagged and redone.
    pub wrong: String,
}

// ---------------------------------------------------------------- results

/// What the seed chose, for the game to play the same run the server will replay.
#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct Plan {
    pub template: &'static str,
    /// Item, call or beat ids in play order (empty for Hazard Hunt and Procedure Bench).
    pub order: Vec<String>,
    /// Conveyor Sort: `order` dealt into waves.
    pub waves: Vec<Vec<String>>,
    /// Procedure Bench: the inherited job in play, if any.
    pub inherited: Option<String>,
    /// Procedure Bench: the condition in play, if the bench has any.
    pub condition: Option<String>,
}

#[derive(Debug, Clone, Copy, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum Verdict {
    Correct,
    /// Hazard Hunt: found, wrong reason. Half credit.
    Partial,
    Wrong,
    Missed,
}

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct ItemResult {
    pub id: String,
    pub verdict: Verdict,
    pub critical: bool,
    /// What the learner chose, when they chose something.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub chose: Option<String>,
}

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct GameResult {
    pub template: &'static str,
    /// 0 to [`MAX_TIME_BONUS`], on a pass only.
    pub time_bonus: u32,
    /// Shift Call's hard-hat tally (can go negative). 0 elsewhere.
    pub hats: i64,
    /// Arcade points: score and bonus times 10, plus hats times 5. Never below 0.
    pub arcade_points: u32,
    pub items: Vec<ItemResult>,
    /// Ordered Shift Call: beats whose gate wasn't met on the learner's path. They are
    /// left out of `items` and the score. Absent when empty.
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub skipped: Vec<String>,
}

// ---------------------------------------------------------------- validation

impl Game {
    pub fn validate(&self) -> Result<(), SimError> {
        let bad = |why: String| Err(SimError::BadScenario(why));
        if self.format != GAME_FORMAT {
            return bad(format!("game format must be {GAME_FORMAT}"));
        }
        if self.id.trim().is_empty() {
            return bad("id is required".into());
        }
        if self.pass_score > 100 {
            return bad("passScore must be 0 to 100".into());
        }
        match &self.game {
            Rules::HazardHunt(h) => h.validate(),
            Rules::ConveyorSort(c) => {
                if c.waves == 0 || c.waves > 5 {
                    return bad("waves must be 1 to 5".into());
                }
                if c.hold_slots > 3 {
                    return bad("holdSlots must be 0 to 3".into());
                }
                if (c.items.len() as u64) < u64::from(c.waves) {
                    return bad("need at least one item per wave".into());
                }
                routed(&c.bins, &c.items, "bin")
            }
            Rules::Switchboard(s) => routed(&s.sockets, &s.calls, "socket"),
            Rules::ShiftCall(s) => s.validate(),
            Rules::ProcedureBench(b) => b.validate(self.pass_score),
        }
    }
}

fn unique<'a>(
    ids: impl IntoIterator<Item = &'a str>,
    what: &str,
) -> Result<BTreeSet<&'a str>, SimError> {
    let mut seen = BTreeSet::new();
    for id in ids {
        if id.trim().is_empty() || id.contains(':') {
            return Err(SimError::BadScenario(format!(
                "{what} ids must be non-empty and contain no ':' ({id:?})"
            )));
        }
        if !seen.insert(id) {
            return Err(SimError::BadScenario(format!(
                "{what} id {id:?} is used twice"
            )));
        }
    }
    if seen.len() > MAX_ITEMS {
        return Err(SimError::BadScenario(format!(
            "at most {MAX_ITEMS} {what}s"
        )));
    }
    Ok(seen)
}

fn routed(targets: &[String], items: &[Item], target: &str) -> Result<(), SimError> {
    let targets = unique(targets.iter().map(String::as_str), target)?;
    if targets.len() < 2 {
        return Err(SimError::BadScenario(format!(
            "needs at least two {target}s"
        )));
    }
    unique(items.iter().map(|i| i.id.as_str()), "item")?;
    if items.is_empty() {
        return Err(SimError::BadScenario("needs at least one item".into()));
    }
    for item in items {
        if !targets.contains(item.to.as_str()) {
            return Err(SimError::BadScenario(format!(
                "item {:?} goes to unknown {target} {:?}",
                item.id, item.to
            )));
        }
    }
    Ok(())
}

impl Hunt {
    fn validate(&self) -> Result<(), SimError> {
        let bad = |why: String| Err(SimError::BadScenario(why));
        unique(self.spots.iter().map(|s| s.id.as_str()), "spot")?;
        let reasons = unique(self.reasons.iter().map(String::as_str), "reason")?;
        let hazards = self.spots.iter().filter(|s| s.reason.is_some()).count();
        if hazards == 0 {
            return bad("a hunt needs at least one hazard".into());
        }
        if reasons.len() < 2 {
            return bad("a hunt needs at least two reasons to choose from".into());
        }
        for spot in &self.spots {
            match &spot.reason {
                Some(r) if !reasons.contains(r.as_str()) => {
                    return bad(format!("spot {:?} has unknown reason {r:?}", spot.id))
                }
                None if spot.critical => {
                    return bad(format!("spot {:?} is critical but not a hazard", spot.id))
                }
                _ => {}
            }
        }
        if (self.tags as usize) < hazards || self.tags as usize > self.spots.len() {
            return bad(format!(
                "tags must be from {hazards} (the hazards) to {} (the spots)",
                self.spots.len()
            ));
        }
        Ok(())
    }
}

impl ShiftCall {
    fn validate(&self) -> Result<(), SimError> {
        unique(self.beats.iter().map(|b| b.id.as_str()), "beat")?;
        if self.beats.is_empty() {
            return Err(SimError::BadScenario("needs at least one beat".into()));
        }
        for beat in &self.beats {
            let choices = unique(beat.choices.iter().map(String::as_str), "choice")?;
            if choices.len() < 2 || !choices.contains(beat.correct.as_str()) {
                return Err(SimError::BadScenario(format!(
                    "beat {:?} needs two or more choices including its correct one",
                    beat.id
                )));
            }
            if let Some([from, to]) = beat.stop_window {
                if from >= to {
                    return Err(SimError::BadScenario(format!(
                        "beat {:?} has an empty stop window",
                        beat.id
                    )));
                }
            }
            if let Some(gate) = &beat.after {
                if !self.ordered {
                    return Err(SimError::BadScenario(format!(
                        "beat {:?} has `after` but the game isn't `ordered`",
                        beat.id
                    )));
                }
                let Some(parent) = self.beats.iter().find(|b| b.id == gate.beat) else {
                    return Err(SimError::BadScenario(format!(
                        "beat {:?} waits on unknown beat {:?}",
                        beat.id, gate.beat
                    )));
                };
                if let Some(choice) = &gate.choice {
                    if !parent.choices.contains(choice) {
                        return Err(SimError::BadScenario(format!(
                            "beat {:?} waits on choice {:?}, which beat {:?} doesn't offer",
                            beat.id, choice, parent.id
                        )));
                    }
                }
            }
        }
        // Each beat has at most one gate, so a cycle is a chain of gates that comes back
        // round. Walking up from every beat finds one, and names the beat it starts at.
        for beat in &self.beats {
            let mut at = beat;
            for _ in 0..self.beats.len() {
                let Some(gate) = &at.after else { break };
                if gate.beat == beat.id {
                    return Err(SimError::BadScenario(format!(
                        "beat {:?} waits on itself through a cycle of `after` gates",
                        beat.id
                    )));
                }
                match self.beats.iter().find(|b| b.id == gate.beat) {
                    Some(next) => at = next,
                    None => break,
                }
            }
        }
        Ok(())
    }

    /// Story order: the file's order, except that a beat never comes before the beat it
    /// waits on (a stable topological sort). Only called on a validated game.
    fn story_order(&self) -> Vec<String> {
        let mut out: Vec<String> = Vec::with_capacity(self.beats.len());
        while out.len() < self.beats.len() {
            let before = out.len();
            for beat in &self.beats {
                if out.contains(&beat.id) {
                    continue;
                }
                let ready = beat.after.as_ref().is_none_or(|g| out.contains(&g.beat));
                if ready {
                    out.push(beat.id.clone());
                    // Start again from the top, so a beat freed by this one doesn't jump
                    // ahead of an earlier beat in the file.
                    break;
                }
            }
            if out.len() == before {
                break; // a cycle: validate rejects these
            }
        }
        out
    }

    /// Is this beat on the learner's path, given the answers so far? `None` while its
    /// gate beat is still waiting for an answer.
    fn live(&self, beat: &Beat, answered: &BTreeMap<&str, String>) -> Option<bool> {
        let Some(gate) = &beat.after else {
            return Some(true);
        };
        let parent = self.beats.iter().find(|b| b.id == gate.beat)?;
        match self.live(parent, answered) {
            Some(true) => {}
            other => return other,
        }
        let chose = answered.get(gate.beat.as_str())?;
        Some(gate.choice.as_ref().is_none_or(|c| c == chose))
    }
}

impl Bench {
    fn validate(&self, pass_score: u32) -> Result<(), SimError> {
        let bad = |why: String| Err(SimError::BadScenario(why));
        let ids = unique(
            self.steps
                .iter()
                .map(|s| s.id.as_str())
                .chain(self.traps.iter().map(|t| t.id.as_str())),
            "step or trap",
        )?;
        let conditions = unique(self.conditions.iter().map(|c| c.id.as_str()), "condition")?;
        for c in &self.conditions {
            if c.weight == 0 || c.weight > 1000 {
                return bad(format!("condition {:?} needs a weight of 1 to 1000", c.id));
            }
        }
        for step in &self.steps {
            if let Some(c) = &step.only_when {
                if !conditions.contains(c.as_str()) {
                    return bad(format!(
                        "step {:?} is only for unknown condition {c:?}",
                        step.id
                    ));
                }
            }
        }
        if self.steps.is_empty() {
            return bad("needs at least one step".into());
        }
        if self.critical_cap >= pass_score && self.steps.iter().any(|s| s.critical) {
            return bad("criticalCap must be below passScore".into());
        }
        for step in &self.steps {
            for dep in &step.after {
                if !ids.contains(dep.as_str()) {
                    return bad(format!(
                        "step {:?} comes after unknown step {dep:?}",
                        step.id
                    ));
                }
            }
        }
        // Reuse the procedure validator for prerequisite loops.
        let as_procedure = crate::Scenario {
            id: "bench".into(),
            format: 1,
            steps: self
                .steps
                .iter()
                .map(|s| crate::Step {
                    id: s.id.clone(),
                    points: 1,
                    required: false,
                    after: s.after.clone(),
                })
                .collect(),
            pass_score: 0,
            penalty_points: 0,
            faults: vec![],
            deductions: vec![],
            max_deductions: 0,
            min_duration_ms: 0,
        };
        as_procedure.validate()?;
        unique(
            self.inherited.iter().map(|i| i.id.as_str()),
            "inherited job",
        )?;
        for job in &self.inherited {
            let is_step = |id: &str| {
                self.steps
                    .iter()
                    .any(|s| s.id == id && s.only_when.is_none())
            };
            if !is_step(&job.wrong) || job.done.contains(&job.wrong) {
                return bad(format!(
                    "inherited job {:?} needs a wrong step that isn't in done",
                    job.id
                ));
            }
            let done: BTreeSet<&str> = job.done.iter().map(String::as_str).collect();
            for id in &job.done {
                let Some(step) = self.steps.iter().find(|s| &s.id == id) else {
                    return bad(format!(
                        "inherited job {:?} names unknown step {id:?}",
                        job.id
                    ));
                };
                // Last shift's work must itself be possible: everything done has its
                // prerequisites done, or is waiting on the wrong step.
                if let Some(dep) = step
                    .after
                    .iter()
                    .find(|d| !done.contains(d.as_str()) && **d != job.wrong)
                {
                    return bad(format!(
                        "inherited job {:?}: {id:?} is done but {dep:?} isn't",
                        job.id
                    ));
                }
            }
        }
        Ok(())
    }
}

// ---------------------------------------------------------------- planning

/// Fisher–Yates over the ids, drawing from the seed.
fn shuffled(ids: impl Iterator<Item = String>, rng: &mut Rng) -> Vec<String> {
    let mut ids: Vec<String> = ids.collect();
    for i in (1..ids.len()).rev() {
        let j = usize::try_from(rng.below(i as u64 + 1)).unwrap_or(0);
        ids.swap(i, j);
    }
    ids
}

/// What a seed decides for this game. The game calls this at launch; [`replay`] calls it
/// again, so both sides agree on the run.
pub fn plan(game: &Game, seed: u64) -> Result<Plan, SimError> {
    game.validate()?;
    let mut rng = Rng::new(seed);
    let template = game.game.template();
    let mut out = Plan {
        template,
        order: vec![],
        waves: vec![],
        inherited: None,
        condition: None,
    };
    match &game.game {
        Rules::HazardHunt(_) => {}
        Rules::ConveyorSort(c) => {
            out.order = shuffled(c.items.iter().map(|i| i.id.clone()), &mut rng);
            // Deal in play order. Later waves get any extra items, so the belt only
            // gets busier as the run goes on.
            let waves = c.waves as usize;
            let base = out.order.len() / waves;
            let extra = out.order.len() % waves;
            let mut sizes: Vec<usize> = (0..waves).map(|w| base + usize::from(w < extra)).collect();
            sizes.reverse();
            let mut at = 0;
            for size in sizes {
                out.waves.push(out.order[at..at + size].to_vec());
                at += size;
            }
        }
        Rules::Switchboard(s) => {
            out.order = shuffled(s.calls.iter().map(|i| i.id.clone()), &mut rng);
        }
        Rules::ShiftCall(s) => {
            // A role-play tells a story, so it isn't shuffled. Its variety comes from
            // the learner's own choices (the `after` branches), not the seed.
            out.order = if s.ordered {
                s.story_order()
            } else {
                shuffled(s.beats.iter().map(|b| b.id.clone()), &mut rng)
            };
        }
        Rules::ProcedureBench(b) => {
            if !b.inherited.is_empty() {
                // One draw over jobs plus a fresh start, so a fresh job is always possible.
                let pick = usize::try_from(rng.below(b.inherited.len() as u64 + 1)).unwrap_or(0);
                out.inherited = b.inherited.get(pick).map(|j| j.id.clone());
            }
            // Drawn after the inherited job, from the same generator.
            if !b.conditions.is_empty() {
                let total: u64 = b.conditions.iter().map(|c| u64::from(c.weight)).sum();
                let mut pick = rng.below(total);
                for c in &b.conditions {
                    if pick < u64::from(c.weight) {
                        out.condition = Some(c.id.clone());
                        break;
                    }
                    pick -= u64::from(c.weight);
                }
            }
        }
    }
    Ok(out)
}

// ---------------------------------------------------------------- replay

/// Tally kept while reading a log, turned into an [`Outcome`] at the end.
#[derive(Default)]
struct Tally {
    earned: u32,
    total: u32,
    items: Vec<ItemResult>,
    hits: Vec<DeductionHit>,
    violations: Vec<Violation>,
    missed_required: Vec<String>,
    critical: Option<String>,
    hats: i64,
    cap: Option<u32>,
    skipped: Vec<String>,
}

impl Tally {
    fn wrong(&mut self, index: usize, t: u64, id: &str, critical: bool) {
        self.hits.push(DeductionHit {
            index,
            id: id.to_string(),
            points: 0,
            critical,
            t,
        });
        if critical && self.critical.is_none() {
            self.critical = Some(id.to_string());
        }
    }
}

/// `verb:arg:arg` split into the verb and its arguments.
fn parts(action: &Action) -> (String, Vec<String>) {
    let mut bits = action.step.split(':').map(str::to_string);
    let verb = bits.next().unwrap_or_default();
    (verb, bits.collect())
}

fn bad_log<T>(index: usize, why: impl std::fmt::Display) -> Result<T, SimError> {
    Err(SimError::BadLog(format!("action {index}: {why}")))
}

fn expect(args: &[String], n: usize, index: usize, verb: &str) -> Result<(), SimError> {
    if args.len() == n {
        Ok(())
    } else {
        bad_log(index, format!("{verb} takes {n} argument(s)"))
    }
}

/// Replay a game run and score it.
pub fn replay(game: &Game, seed: u64, actions: &[Action]) -> Result<Outcome, SimError> {
    let plan = plan(game, seed)?;
    if actions.len() > MAX_ACTIONS {
        return Err(SimError::BadLog(format!(
            "{} actions; at most {MAX_ACTIONS}",
            actions.len()
        )));
    }
    let mut last_t = 0;
    for (index, action) in actions.iter().enumerate() {
        if action.t < last_t {
            return bad_log(index, "goes back in time");
        }
        last_t = action.t;
    }

    let mut tally = Tally::default();
    match &game.game {
        Rules::HazardHunt(h) => hunt(h, actions, &mut tally)?,
        Rules::ConveyorSort(c) => conveyor(c, &plan, actions, &mut tally)?,
        Rules::Switchboard(s) => switchboard(s, actions, &mut tally)?,
        Rules::ShiftCall(s) => shift_call(s, &plan, actions, &mut tally)?,
        Rules::ProcedureBench(b) => bench(b, &plan, actions, &mut tally)?,
    }

    let mut score = percent(tally.earned, tally.total);
    if let Some(cap) = tally.cap {
        score = score.min(cap);
    }
    let too_fast = last_t < game.min_duration_ms;
    let passed = score >= game.pass_score
        && tally.critical.is_none()
        && tally.missed_required.is_empty()
        && !too_fast;
    let time_bonus = if passed {
        time_bonus(game.par_time_ms, last_t)
    } else {
        0
    };
    let arcade = (i64::from(score) + i64::from(time_bonus)) * 10 + tally.hats * 5;
    let strikes = u32::try_from(tally.hits.len()).unwrap_or(u32::MAX);
    let completed = tally
        .items
        .iter()
        .filter(|i| i.verdict == Verdict::Correct)
        .map(|i| i.id.clone())
        .collect();

    Ok(Outcome {
        rules_version: RULES_VERSION,
        scenario_id: game.id.clone(),
        // The starting conditions the seed chose, joined, for the debrief and the record.
        fault_id: match (&plan.inherited, &plan.condition) {
            (Some(a), Some(b)) => Some(format!("{a}+{b}")),
            (a, b) => a.clone().or_else(|| b.clone()),
        },
        earned_points: tally.earned,
        total_points: tally.total,
        penalty_points: 0,
        score,
        passed,
        completed_steps: completed,
        missed_required: tally.missed_required,
        violations: tally.violations,
        duration_ms: last_t,
        deductions: tally.hits,
        deduction_points: 0,
        critical: tally.critical,
        strikes,
        struck_out: false,
        too_fast,
        game: Some(GameResult {
            template: plan.template,
            time_bonus,
            hats: tally.hats,
            arcade_points: u32::try_from(arcade.max(0)).unwrap_or(u32::MAX),
            items: tally.items,
            skipped: tally.skipped,
        }),
    })
}

/// Full bonus at or under par, none at twice par, a straight line between.
fn time_bonus(par_ms: u64, took_ms: u64) -> u32 {
    if par_ms == 0 || took_ms >= par_ms.saturating_mul(2) {
        return 0;
    }
    if took_ms <= par_ms {
        return MAX_TIME_BONUS;
    }
    let left = par_ms * 2 - took_ms; // 1..par_ms
    u32::try_from(u64::from(MAX_TIME_BONUS) * left / par_ms).unwrap_or(0)
}

fn hunt(h: &Hunt, actions: &[Action], tally: &mut Tally) -> Result<(), SimError> {
    let mut tagged: BTreeMap<&str, String> = BTreeMap::new();
    for (index, action) in actions.iter().enumerate() {
        let (verb, args) = parts(action);
        if verb != "tag" {
            return bad_log(index, format!("hazard hunt has no {verb:?} action"));
        }
        expect(&args, 2, index, "tag")?;
        let Some(spot) = h.spots.iter().find(|s| s.id == args[0]) else {
            return bad_log(index, format!("no spot {:?}", args[0]));
        };
        if !h.reasons.contains(&args[1]) {
            return bad_log(index, format!("no reason {:?}", args[1]));
        }
        if tagged.contains_key(spot.id.as_str()) {
            return bad_log(index, format!("spot {:?} is already tagged", spot.id));
        }
        if tagged.len() as u32 >= h.tags {
            return bad_log(index, "out of tags");
        }
        if spot.reason.is_none() {
            // A wasted tag on something that was fine costs a point.
            tally.wrong(index, action.t, &spot.id, false);
        }
        tagged.insert(spot.id.as_str(), args[1].clone());
    }
    let mut decoys: u32 = 0;
    for spot in &h.spots {
        let chose = tagged.get(spot.id.as_str()).cloned();
        let verdict = match (&spot.reason, &chose) {
            (Some(reason), Some(c)) if c == reason => Verdict::Correct,
            (Some(_), Some(_)) => Verdict::Partial,
            (Some(_), None) => Verdict::Missed,
            (None, Some(_)) => Verdict::Wrong,
            (None, None) => Verdict::Correct,
        };
        if spot.reason.is_some() {
            tally.total += 2;
            tally.earned += match verdict {
                Verdict::Correct => 2,
                Verdict::Partial => 1,
                _ => 0,
            };
            if verdict == Verdict::Missed && spot.critical {
                tally.missed_required.push(spot.id.clone());
                if tally.critical.is_none() {
                    tally.critical = Some(spot.id.clone());
                }
            }
        } else if verdict == Verdict::Wrong {
            decoys += 1;
        }
        tally.items.push(ItemResult {
            id: spot.id.clone(),
            verdict,
            critical: spot.critical,
            chose,
        });
    }
    tally.earned = tally.earned.saturating_sub(decoys);
    Ok(())
}

fn conveyor(
    c: &Conveyor,
    plan: &Plan,
    actions: &[Action],
    tally: &mut Tally,
) -> Result<(), SimError> {
    let wave_of: BTreeMap<&str, usize> = plan
        .waves
        .iter()
        .enumerate()
        .flat_map(|(w, ids)| ids.iter().map(move |id| (id.as_str(), w)))
        .collect();
    let mut resolved: BTreeMap<&str, Option<String>> = BTreeMap::new();
    let mut held: BTreeSet<&str> = BTreeSet::new();
    for (index, action) in actions.iter().enumerate() {
        let (verb, args) = parts(action);
        let id = args.first().map(String::as_str).unwrap_or_default();
        let Some(item) = c.items.iter().find(|i| i.id == id) else {
            return bad_log(index, format!("no item {id:?}"));
        };
        if resolved.contains_key(item.id.as_str()) {
            return bad_log(index, format!("item {id:?} is already off the belt"));
        }
        // An item rides in its wave: every earlier-wave item must be off the belt or held.
        let wave = wave_of[item.id.as_str()];
        if !held.contains(item.id.as_str()) {
            if let Some(early) = c.items.iter().find(|i| {
                wave_of[i.id.as_str()] < wave
                    && !resolved.contains_key(i.id.as_str())
                    && !held.contains(i.id.as_str())
            }) {
                return bad_log(
                    index,
                    format!(
                        "{id:?} is in wave {}, but {:?} is still on the belt",
                        wave + 1,
                        early.id
                    ),
                );
            }
        }
        match verb.as_str() {
            "hold" => {
                expect(&args, 1, index, "hold")?;
                if held.contains(item.id.as_str()) || held.len() as u32 >= c.hold_slots {
                    return bad_log(index, "the hold bay is full or already has it");
                }
                held.insert(item.id.as_str());
            }
            "sort" => {
                expect(&args, 2, index, "sort")?;
                if !c.bins.contains(&args[1]) {
                    return bad_log(index, format!("no bin {:?}", args[1]));
                }
                held.remove(item.id.as_str());
                if args[1] != item.to {
                    tally.wrong(index, action.t, &item.id, item.critical);
                }
                resolved.insert(item.id.as_str(), Some(args[1].clone()));
            }
            "miss" => {
                expect(&args, 1, index, "miss")?;
                if held.contains(item.id.as_str()) {
                    return bad_log(index, "a held item can't fall off the belt");
                }
                resolved.insert(item.id.as_str(), None);
            }
            other => return bad_log(index, format!("conveyor sort has no {other:?} action")),
        }
    }
    routed_results(&c.items, &resolved, tally);
    Ok(())
}

fn switchboard(s: &Switchboard, actions: &[Action], tally: &mut Tally) -> Result<(), SimError> {
    let mut resolved: BTreeMap<&str, Option<String>> = BTreeMap::new();
    for (index, action) in actions.iter().enumerate() {
        let (verb, args) = parts(action);
        let id = args.first().map(String::as_str).unwrap_or_default();
        let Some(call) = s.calls.iter().find(|i| i.id == id) else {
            return bad_log(index, format!("no call {id:?}"));
        };
        if resolved.contains_key(call.id.as_str()) {
            return bad_log(index, format!("call {id:?} is already answered"));
        }
        match verb.as_str() {
            "patch" => {
                expect(&args, 2, index, "patch")?;
                if !s.sockets.contains(&args[1]) {
                    return bad_log(index, format!("no socket {:?}", args[1]));
                }
                if args[1] != call.to {
                    tally.wrong(index, action.t, &call.id, call.critical);
                }
                resolved.insert(call.id.as_str(), Some(args[1].clone()));
            }
            "drop" => {
                expect(&args, 1, index, "drop")?;
                resolved.insert(call.id.as_str(), None);
            }
            other => return bad_log(index, format!("switchboard has no {other:?} action")),
        }
    }
    routed_results(&s.calls, &resolved, tally);
    Ok(())
}

/// Conveyor and Switchboard score alike: one point per item sent to the right place.
fn routed_results(items: &[Item], resolved: &BTreeMap<&str, Option<String>>, tally: &mut Tally) {
    for item in items {
        let chose = resolved.get(item.id.as_str()).cloned().flatten();
        let verdict = match &chose {
            Some(to) if *to == item.to => Verdict::Correct,
            Some(_) => Verdict::Wrong,
            None => Verdict::Missed,
        };
        tally.total += 1;
        if verdict == Verdict::Correct {
            tally.earned += 1;
        }
        if verdict == Verdict::Missed && item.critical {
            tally.missed_required.push(item.id.clone());
        }
        tally.items.push(ItemResult {
            id: item.id.clone(),
            verdict,
            critical: item.critical,
            chose,
        });
    }
}

fn shift_call(
    s: &ShiftCall,
    plan: &Plan,
    actions: &[Action],
    tally: &mut Tally,
) -> Result<(), SimError> {
    let mut started: BTreeMap<&str, u64> = BTreeMap::new();
    let mut stopped: BTreeMap<&str, u64> = BTreeMap::new();
    let mut answered: BTreeMap<&str, String> = BTreeMap::new();
    for (index, action) in actions.iter().enumerate() {
        let (verb, args) = parts(action);
        let id = args.first().map(String::as_str).unwrap_or_default();
        let Some(beat) = s.beats.iter().find(|b| b.id == id) else {
            return bad_log(index, format!("no beat {id:?}"));
        };
        let key = beat.id.as_str();
        match verb.as_str() {
            "start" => {
                expect(&args, 1, index, "start")?;
                if started.contains_key(key) {
                    return bad_log(index, format!("beat {id:?} started twice"));
                }
                if s.ordered {
                    // Story order, one beat at a time, and only beats on this path.
                    match s.live(beat, &answered) {
                        None => return bad_log(index, format!("beat {id:?} isn't open yet")),
                        Some(false) => {
                            return bad_log(index, format!("beat {id:?} isn't on this path"))
                        }
                        Some(true) => {}
                    }
                    for earlier in plan.order.iter().take_while(|b| *b != key) {
                        let e = s.beats.iter().find(|b| b.id == *earlier);
                        let open = e.and_then(|e| s.live(e, &answered)) == Some(true);
                        if open && !answered.contains_key(earlier.as_str()) {
                            return bad_log(index, format!("beat {earlier:?} comes first"));
                        }
                    }
                }
                started.insert(key, action.t);
            }
            "stop" => {
                expect(&args, 1, index, "stop")?;
                if !started.contains_key(key) || answered.contains_key(key) {
                    return bad_log(index, "STOP must come after start and before the answer");
                }
                stopped.entry(key).or_insert(action.t);
            }
            "answer" => {
                expect(&args, 3, index, "answer")?;
                if !started.contains_key(key) || answered.contains_key(key) {
                    return bad_log(index, format!("beat {id:?} isn't waiting for an answer"));
                }
                if !beat.choices.contains(&args[1]) {
                    return bad_log(index, format!("no choice {:?}", args[1]));
                }
                let hats: u32 = match args[2].parse() {
                    Ok(n) if (1..=MAX_WAGER).contains(&n) => n,
                    _ => return bad_log(index, format!("wager 1 to {MAX_WAGER} hard hats")),
                };
                let right = args[1] == beat.correct;
                tally.hats += if right {
                    i64::from(hats)
                } else {
                    -i64::from(hats)
                };
                if !right {
                    tally.wrong(index, action.t, &beat.id, beat.critical);
                }
                answered.insert(key, args[1].clone());
            }
            other => return bad_log(index, format!("shift call has no {other:?} action")),
        }
    }
    // Results in file order, as before. In an ordered game only beats on the learner's
    // path count; the rest are reported as skipped. (Unordered games have no gates.)
    for beat in &s.beats {
        if s.live(beat, &answered) != Some(true) {
            tally.skipped.push(beat.id.clone());
            continue;
        }
        let key = beat.id.as_str();
        let chose = answered.get(key).cloned();
        let verdict = match &chose {
            Some(c) if *c == beat.correct => Verdict::Correct,
            Some(_) => Verdict::Wrong,
            None => Verdict::Missed,
        };
        tally.total += 1;
        if verdict == Verdict::Correct {
            tally.earned += 1;
            // A sharp STOP, inside the window the problem shows, earns one more hat.
            if let (Some([from, to]), Some(start), Some(stop)) =
                (beat.stop_window, started.get(key), stopped.get(key))
            {
                let at = stop - start;
                if (from..=to).contains(&at) {
                    tally.hats += 1;
                }
            }
        }
        if verdict == Verdict::Missed && beat.critical {
            tally.missed_required.push(beat.id.clone());
        }
        tally.items.push(ItemResult {
            id: beat.id.clone(),
            verdict,
            critical: beat.critical,
            chose,
        });
    }
    Ok(())
}

fn bench(b: &Bench, plan: &Plan, actions: &[Action], tally: &mut Tally) -> Result<(), SimError> {
    let job = plan
        .inherited
        .as_ref()
        .and_then(|id| b.inherited.iter().find(|j| &j.id == id));
    let mut done: BTreeSet<&str> = job
        .map(|j| j.done.iter().map(String::as_str).collect())
        .unwrap_or_default();
    let pre_done = done.clone();
    let mut flagged = false;
    let mut bad_order: BTreeSet<&str> = BTreeSet::new();
    let mut penalty: u32 = 0;

    for (index, action) in actions.iter().enumerate() {
        let (verb, args) = parts(action);
        let id = args.first().map(String::as_str).unwrap_or_default();
        if let Some(trap) = b.traps.iter().find(|t| t.id == id) {
            if verb != "do" || args.len() != 1 {
                return bad_log(index, format!("{id:?} is a trap: only do:{id}"));
            }
            penalty += 1;
            tally.wrong(index, action.t, &trap.id, trap.critical);
            continue;
        }
        let Some(step) = b.steps.iter().find(|s| s.id == id) else {
            return bad_log(index, format!("no step {id:?}"));
        };
        let in_play = step.only_when.is_none() || step.only_when == plan.condition;
        match verb.as_str() {
            "do" if !in_play => {
                expect(&args, 1, index, "do")?;
                // A step this job doesn't need: wasted effort, a point.
                penalty += 1;
                tally.wrong(index, action.t, &step.id, false);
            }
            "flag" => {
                expect(&args, 1, index, "flag")?;
                if job.is_some_and(|j| j.wrong == step.id) {
                    flagged = true;
                } else {
                    // Flagging good work as bad costs a point.
                    penalty += 1;
                    tally.wrong(index, action.t, &format!("flag:{}", step.id), false);
                }
            }
            "do" => {
                expect(&args, 1, index, "do")?;
                if done.contains(step.id.as_str()) {
                    continue;
                }
                let wrong_unflagged = job.is_some_and(|j| j.wrong == step.id) && !flagged;
                let missing: Vec<String> = step
                    .after
                    .iter()
                    .filter(|d| !done.contains(d.as_str()))
                    .cloned()
                    .collect();
                if missing.is_empty() && !wrong_unflagged {
                    done.insert(step.id.as_str());
                } else {
                    penalty += 1;
                    if step.critical {
                        bad_order.insert(step.id.as_str());
                    }
                    tally.violations.push(Violation {
                        index,
                        step: step.id.clone(),
                        kind: ViolationKind::OutOfOrder,
                        missing,
                    });
                }
            }
            other => return bad_log(index, format!("procedure bench has no {other:?} action")),
        }
    }

    for step in &b.steps {
        if pre_done.contains(step.id.as_str()) {
            continue; // last shift's work isn't the learner's to score
        }
        if step.only_when.is_some() && step.only_when != plan.condition {
            continue; // not needed on this job
        }
        let ok = done.contains(step.id.as_str());
        tally.total += 1;
        if ok {
            tally.earned += 1;
        }
        let verdict = if !ok {
            Verdict::Missed
        } else if bad_order.contains(step.id.as_str()) {
            Verdict::Partial
        } else {
            Verdict::Correct
        };
        if step.critical && (!ok || bad_order.contains(step.id.as_str())) {
            tally.cap = Some(b.critical_cap);
            if !ok {
                tally.missed_required.push(step.id.clone());
            }
        }
        tally.items.push(ItemResult {
            id: step.id.clone(),
            verdict,
            critical: step.critical,
            chose: None,
        });
    }
    if let Some(j) = job {
        tally.total += 1;
        if flagged {
            tally.earned += 1;
        } else {
            tally.missed_required.push(format!("flag:{}", j.wrong));
        }
        tally.items.push(ItemResult {
            id: format!("flag:{}", j.wrong),
            verdict: if flagged {
                Verdict::Correct
            } else {
                Verdict::Missed
            },
            critical: true,
            chose: None,
        });
    }
    tally.earned = tally.earned.saturating_sub(penalty);
    Ok(())
}
