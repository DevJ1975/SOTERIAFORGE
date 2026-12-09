use std::collections::{BTreeMap, BTreeSet};

use serde::{Deserialize, Serialize};

use crate::{Rng, SimError};

pub const MAX_STEPS: usize = 500;
pub const MAX_FAULTS: usize = 100;
pub const MAX_DEDUCTIONS: usize = 500;

/// The newest scenario format this version of the rules reads.
///
/// - **1, procedure:** steps earn points; the score is the share of points earned.
/// - **2, deductions:** the score starts at 100 and each deduction in the log takes its
///   points off. Steps are milestones the run must reach (they may be worth 0). A
///   critical deduction fails the run, as do too many deductions or an impossible
///   duration. Made for continuous simulators (a driving game) whose mistakes the
///   client judges and logs, and whose progress shows as milestones.
pub const SCENARIO_FORMAT: u32 = 2;

/// A procedure to carry out: steps, the order they depend on, and what they are worth.
#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Scenario {
    pub id: String,
    /// Must equal [`SCENARIO_FORMAT`].
    pub format: u32,
    pub steps: Vec<Step>,
    /// Score (0–100) needed to pass, on top of doing every required step.
    pub pass_score: u32,
    /// Points lost each time a step is performed before its prerequisites.
    #[serde(default)]
    pub penalty_points: u32,
    /// Conditions a run may start in. The launch seed picks one, so learners can't
    /// memorise a single run.
    #[serde(default)]
    pub faults: Vec<Fault>,
    /// Format 2: mistakes the log may report, each costing points every time.
    #[serde(default)]
    pub deductions: Vec<Deduction>,
    /// Format 2: the run fails once this many deductions that cost points and are not
    /// critical have been logged (a strike-out). 0 means no limit.
    #[serde(default)]
    pub max_deductions: u32,
    /// Format 2: a run that reaches its last action sooner than this can't have been
    /// played, so it fails. 0 means no minimum.
    #[serde(default)]
    pub min_duration_ms: u64,
}

#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Deduction {
    pub id: String,
    /// 0 to 100, taken off the score each time it is logged.
    pub points: u32,
    /// Logged even once, the run fails.
    #[serde(default)]
    pub critical: bool,
}

#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Step {
    pub id: String,
    pub points: u32,
    /// A run can't pass without it.
    #[serde(default)]
    pub required: bool,
    /// Steps that must already be done.
    #[serde(default)]
    pub after: Vec<String>,
}

#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Fault {
    pub id: String,
    /// Steps that become required when this fault is the one in play.
    pub requires: Vec<String>,
    /// How likely this fault is against the others (format 2; format 1 faults are all 1).
    #[serde(default = "one")]
    pub weight: u32,
}

fn one() -> u32 {
    1
}

impl Scenario {
    pub fn step(&self, id: &str) -> Option<&Step> {
        self.steps.iter().find(|s| s.id == id)
    }

    pub fn deduction(&self, id: &str) -> Option<&Deduction> {
        self.deductions.iter().find(|d| d.id == id)
    }

    /// The fault a seed selects; `None` when the scenario has no faults.
    ///
    /// One draw of `below(total weight)`, then the fault whose share of the weights
    /// holds it. With every weight 1 that is exactly the format 1 pick, `below(count)`.
    pub fn fault_for(&self, seed: u64) -> Option<&Fault> {
        if self.faults.is_empty() {
            return None;
        }
        let total: u64 = self.faults.iter().map(|f| u64::from(f.weight)).sum();
        let mut pick = Rng::new(seed).below(total);
        for fault in &self.faults {
            let w = u64::from(fault.weight);
            if pick < w {
                return Some(fault);
            }
            pick -= w;
        }
        None
    }

    pub fn is_required(&self, step: &Step, fault: Option<&Fault>) -> bool {
        step.required || fault.is_some_and(|f| f.requires.contains(&step.id))
    }

    pub fn validate(&self) -> Result<(), SimError> {
        let bad = |why: String| Err(SimError::BadScenario(why));
        if self.format == 0 || self.format > SCENARIO_FORMAT {
            return bad(format!(
                "format {} isn't supported (1 to {SCENARIO_FORMAT})",
                self.format
            ));
        }
        let deducting = self.format >= 2;
        if !deducting
            && (!self.deductions.is_empty()
                || self.max_deductions != 0
                || self.min_duration_ms != 0
                || self.faults.iter().any(|f| f.weight != 1))
        {
            return bad(
                "deductions, maxDeductions, minDurationMs and fault weights need format 2".into(),
            );
        }
        if self.deductions.len() > MAX_DEDUCTIONS {
            return bad(format!("at most {MAX_DEDUCTIONS} deductions"));
        }
        if self.id.trim().is_empty() {
            return bad("id is required".into());
        }
        if self.steps.is_empty() || self.steps.len() > MAX_STEPS {
            return bad(format!("needs 1 to {MAX_STEPS} steps"));
        }
        if self.faults.len() > MAX_FAULTS {
            return bad(format!("at most {MAX_FAULTS} faults"));
        }
        if self.pass_score > 100 {
            return bad("passScore must be 0 to 100".into());
        }

        let mut ids = BTreeSet::new();
        let mut total: u32 = 0;
        for step in &self.steps {
            if step.id.trim().is_empty() {
                return bad("every step needs an id".into());
            }
            if !ids.insert(step.id.as_str()) {
                return bad(format!("step id {:?} is used twice", step.id));
            }
            total = match total.checked_add(step.points) {
                Some(sum) => sum,
                None => return bad("step points add up to more than a u32".into()),
            };
        }
        if total == 0 && !deducting {
            return bad("the steps are worth no points".into());
        }
        for deduction in &self.deductions {
            if deduction.id.trim().is_empty() {
                return bad("every deduction needs an id".into());
            }
            if !ids.insert(deduction.id.as_str()) {
                return bad(format!(
                    "id {:?} is used twice (steps and deductions share ids)",
                    deduction.id
                ));
            }
            if deduction.points > 100 {
                return bad(format!(
                    "deduction {:?} is worth more than 100",
                    deduction.id
                ));
            }
        }
        for step in &self.steps {
            for dep in &step.after {
                if self.step(dep).is_none() {
                    return bad(format!(
                        "step {:?} comes after unknown step {dep:?}",
                        step.id
                    ));
                }
            }
        }
        if let Some(id) = self.step_in_a_cycle() {
            return bad(format!(
                "step {id:?} can never be done: its prerequisites form a loop"
            ));
        }

        let mut fault_ids = BTreeSet::new();
        for fault in &self.faults {
            if fault.id.trim().is_empty() || !fault_ids.insert(fault.id.as_str()) {
                return bad("fault ids must be present and unique".into());
            }
            if fault.weight == 0 || fault.weight > 1_000_000 {
                return bad(format!(
                    "fault {:?} needs a weight of 1 to 1000000",
                    fault.id
                ));
            }
            for id in &fault.requires {
                if self.step(id).is_none() {
                    return bad(format!("fault {:?} requires unknown step {id:?}", fault.id));
                }
            }
        }
        Ok(())
    }

    /// A step that can never be completed because its prerequisites loop (Kahn's algorithm).
    fn step_in_a_cycle(&self) -> Option<&str> {
        let mut waiting: BTreeMap<&str, usize> = self
            .steps
            .iter()
            .map(|s| (s.id.as_str(), s.after.len()))
            .collect();
        let mut ready: Vec<&str> = waiting
            .iter()
            .filter(|(_, n)| **n == 0)
            .map(|(id, _)| *id)
            .collect();
        let mut cleared = 0;
        while let Some(id) = ready.pop() {
            cleared += 1;
            for step in &self.steps {
                let uses = step.after.iter().filter(|dep| dep.as_str() == id).count();
                if uses == 0 {
                    continue;
                }
                let left = waiting.get_mut(step.id.as_str())?;
                *left -= uses;
                if *left == 0 {
                    ready.push(step.id.as_str());
                }
            }
        }
        if cleared == self.steps.len() {
            return None;
        }
        waiting.into_iter().find(|(_, n)| *n > 0).map(|(id, _)| id)
    }
}
