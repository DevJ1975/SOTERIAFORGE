//! The suggestion a trainer sees at sign-off.
//!
//! When a live class ends, the trainer sees everyone's minutes present and activities
//! answered, plus a suggested result from the class's [`CreditRule`]. The trainer ticks
//! or overrides each person and signs. Only that signature creates a training record
//! and certificate; this module never decides credit on its own. It exists so the
//! suggestion is the same on the web, the iPad and in reports, and so the reasons are
//! spelled out ("present 41 of 60 minutes") instead of a bare red X.

use serde::{Deserialize, Serialize};

/// What a class asks of a learner before the trainer is shown "suggested: pass".
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct CreditRule {
    /// Share of the class time the learner must be present, in whole percent.
    pub min_present_pct: u8,
    /// Share of the class activities (polls, hunts, game rounds) they must answer, in
    /// whole percent.
    pub min_answered_pct: u8,
}

impl Default for CreditRule {
    /// The plan's default: present for 80% of the class and answered half the activities.
    fn default() -> Self {
        Self {
            min_present_pct: 80,
            min_answered_pct: 50,
        }
    }
}

/// The suggested result.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Suggested {
    Pass,
    Short,
}

/// Why a learner came up short. Each one carries the numbers the trainer needs to see.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum Shortfall {
    Presence {
        present_minutes: u32,
        needed_minutes: u32,
    },
    Activities {
        answered: u32,
        needed: u32,
    },
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CreditSuggestion {
    pub result: Suggested,
    /// Empty when the result is a pass.
    pub shortfalls: Vec<Shortfall>,
}

/// Suggest a result for one learner.
///
/// - `class_minutes`: how long the class ran (start to end, breakouts included).
/// - `present_minutes`: minutes counted by the heartbeat rule (gaps over 90 s are not
///   counted). Capped at `class_minutes` in case a clock disagreed.
/// - `activities` / `answered`: activities that ran while the class was live, and how
///   many this learner answered.
///
/// Thresholds round **up** ("80% of 61 minutes" needs 49, not 48.8), so a suggested
/// pass always meets the rule as written. A class with no activities, or that ran for
/// zero minutes, cannot fail that part.
pub fn suggest(
    rule: &CreditRule,
    class_minutes: u32,
    present_minutes: u32,
    activities: u32,
    answered: u32,
) -> CreditSuggestion {
    let present_minutes = present_minutes.min(class_minutes);
    let answered = answered.min(activities);

    let needed_minutes = share_rounded_up(class_minutes, rule.min_present_pct);
    let needed_answers = share_rounded_up(activities, rule.min_answered_pct);

    let mut shortfalls = Vec::new();
    if present_minutes < needed_minutes {
        shortfalls.push(Shortfall::Presence {
            present_minutes,
            needed_minutes,
        });
    }
    if answered < needed_answers {
        shortfalls.push(Shortfall::Activities {
            answered,
            needed: needed_answers,
        });
    }

    CreditSuggestion {
        result: if shortfalls.is_empty() {
            Suggested::Pass
        } else {
            Suggested::Short
        },
        shortfalls,
    }
}

/// `pct`% of `total`, rounded up, in whole units. Percent above 100 is treated as 100.
fn share_rounded_up(total: u32, pct: u8) -> u32 {
    let pct = u64::from(pct.min(100));
    let total = u64::from(total);
    // Integer ceiling of total * pct / 100; never more than `total`, so it fits in u32.
    ((total * pct).div_ceil(100)) as u32
}
