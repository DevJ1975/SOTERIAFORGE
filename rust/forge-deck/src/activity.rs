//! Activities (the `Game.config` card games): what a learner receives, and grading.
//!
//! The learner's browser used to grade an activity and send the server a score, which
//! the server took on trust. Now the browser sends what the learner did (where each card
//! went, each OK/Defect verdict, the final decision) and the server grades it here. The
//! editor's preview runs the same code as WebAssembly, so the two can't disagree.
//!
//! - [`learner_activity`] takes the answer key out of the kinds the server marks
//!   (`sort_buckets`, `inspect_hotspots`): the right buckets and which spots are defects.
//! - [`grade_activity`] scores a learner's responses, says which items were right, and
//!   applies the activity's optional `passMark`.
//!
//! The scores match the player's long-standing formulas, including JavaScript's
//! `Math.round` (halves round up), so a learner sees the same number as before.

use std::collections::{BTreeMap, BTreeSet};

use serde::{Deserialize, Serialize};
use serde_json::Value;

use crate::DeckError;

/// The largest activity config the API stores (`MAX_CONFIG_BYTES` in apps/games).
pub const MAX_ACTIVITY_BYTES: usize = 100_000;
/// The largest set of responses a learner can send.
pub const MAX_RESPONSE_BYTES: usize = 64 * 1024;
/// More match attempts than this is not a real run.
pub const MAX_MATCH_ATTEMPTS: u32 = 10_000;

/// The kinds of activity, as `config.kind` names them.
pub const ACTIVITY_KINDS: [&str; 5] = [
    "flip_reveal",
    "match_pairs",
    "sort_buckets",
    "scenario_cards",
    "inspect_hotspots",
];

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Card {
    id: String,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Bucket {
    id: String,
    #[serde(default)]
    correct_card_ids: Vec<String>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct ScenarioChoice {
    id: String,
    #[serde(default)]
    is_correct: bool,
    #[serde(default)]
    feedback: Option<String>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Scenario {
    id: String,
    #[serde(default)]
    choices: Vec<ScenarioChoice>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Spot {
    id: String,
    #[serde(default)]
    defect: bool,
}

/// A match pair; grading only counts them.
#[derive(Deserialize)]
struct Pair {}

/// The parts of an activity config that grading reads. Everything else is ignored.
#[derive(Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
enum Activity {
    FlipReveal {
        #[serde(default)]
        cards: Vec<Card>,
    },
    MatchPairs {
        #[serde(default)]
        pairs: Vec<Pair>,
    },
    SortBuckets {
        #[serde(default)]
        cards: Vec<Card>,
        #[serde(default)]
        buckets: Vec<Bucket>,
    },
    ScenarioCards {
        #[serde(default)]
        scenarios: Vec<Scenario>,
    },
    InspectHotspots {
        #[serde(default)]
        spots: Vec<Spot>,
    },
}

/// What the learner did. Each kind reads its own field; the others must be absent.
#[derive(Debug, Default, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Responses {
    /// `sort_buckets`: card id -> bucket id, for every card.
    #[serde(default)]
    pub placements: BTreeMap<String, String>,
    /// `inspect_hotspots`: spot id -> `"ok"` or `"defect"`, for every spot.
    #[serde(default)]
    pub verdicts: BTreeMap<String, String>,
    /// `inspect_hotspots`: `"remove"` (tag out) or `"proceed"` (put it to work).
    #[serde(default)]
    pub decision: Option<String>,
    /// `scenario_cards`: scenario id -> choice id, for every scenario.
    #[serde(default)]
    pub choices: BTreeMap<String, String>,
    /// `match_pairs`: how many pairs of cards the learner turned over.
    #[serde(default)]
    pub attempts: Option<u32>,
    /// `flip_reveal`: card ids the learner turned over (all of them).
    #[serde(default)]
    pub revealed: Vec<String>,
}

/// One gradable item and whether the learner got it right.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ItemMark {
    /// The card, spot or scenario id; `"decision"` for an inspection's final call.
    pub id: String,
    pub correct: bool,
    /// The right answer(s): bucket ids, `"ok"`/`"defect"`, choice ids, or the decision.
    pub expected: Vec<String>,
    /// The author's feedback on the learner's choice (`scenario_cards`).
    #[serde(skip_serializing_if = "Option::is_none")]
    pub feedback: Option<String>,
}

/// The outcome of a run, computed by the server.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ActivityGrade {
    pub kind: String,
    pub total_items: u32,
    pub correct_count: u32,
    /// 0-100. `None` for `flip_reveal`, which is completion only.
    pub score: Option<u8>,
    /// The activity's pass mark, when its author set one.
    pub pass_mark: Option<u8>,
    /// Whether this run completes the lesson: always, unless a pass mark isn't reached.
    pub passed: bool,
    /// `inspect_hotspots`: a truck with a defect was put to work. Scores 0.
    #[serde(rename = "unsafe")]
    pub unsafe_call: bool,
    pub items: Vec<ItemMark>,
}

fn invalid(why: &str) -> DeckError {
    DeckError::Invalid(why.to_string())
}

/// `Math.round(correct / total * 100)`, computed the way JavaScript does it.
///
/// Floating point on purpose: 23/40 is 57.49999... in a double, which JavaScript (and so
/// every score a learner has seen) rounds to 57, not 58. IEEE division and multiplication
/// give the same bits natively and in WebAssembly, so the result is deterministic.
pub fn percent(correct: u32, total: u32) -> u8 {
    if total == 0 {
        return 0;
    }
    let x = f64::from(correct) / f64::from(total) * 100.0;
    // Math.round: the nearest integer, halves toward +infinity.
    let rounded = (x + 0.5).floor();
    rounded.clamp(0.0, 100.0) as u8
}

/// The `passMark` of a config: absent, or a whole number from 0 to 100.
pub fn pass_mark(config: &Value) -> Result<Option<u8>, DeckError> {
    match config.get("passMark") {
        None | Some(Value::Null) => Ok(None),
        Some(v) => v
            .as_u64()
            .filter(|n| *n <= 100)
            .map(|n| Some(n as u8))
            .ok_or_else(|| invalid("passMark must be a whole number from 0 to 100")),
    }
}

fn parse_config(config: &str) -> Result<(Value, Activity), DeckError> {
    if config.len() > MAX_ACTIVITY_BYTES {
        return Err(invalid("The activity is larger than 100 KB."));
    }
    let raw: Value = serde_json::from_str(config)
        .map_err(|e| DeckError::Malformed(format!("Not valid JSON: {e}")))?;
    let kind = raw.get("kind").and_then(Value::as_str).unwrap_or_default();
    if !ACTIVITY_KINDS.contains(&kind) {
        return Err(invalid("This activity has no kind the player knows."));
    }
    let activity: Activity = serde_json::from_value(raw.clone())
        .map_err(|e| DeckError::Malformed(format!("The activity's shape is wrong: {e}")))?;
    Ok((raw, activity))
}

/// The activity as a learner receives it: no answer key for the kinds the server marks.
///
/// `sort_buckets` loses each bucket's `correctCardIds` (sent as `[]`), and
/// `inspect_hotspots` loses each spot's `defect`. The other kinds are unchanged: their
/// players still need their answers (a scenario's instant feedback, matching pairs).
pub fn learner_activity(config: &str) -> Result<String, DeckError> {
    let (mut raw, _) = parse_config(config)?;
    pass_mark(&raw)?;
    match raw.get("kind").and_then(Value::as_str) {
        Some("sort_buckets") => {
            if let Some(buckets) = raw.get_mut("buckets").and_then(Value::as_array_mut) {
                for b in buckets.iter_mut().filter_map(Value::as_object_mut) {
                    b.insert("correctCardIds".into(), Value::Array(vec![]));
                }
            }
        }
        Some("inspect_hotspots") => {
            if let Some(spots) = raw.get_mut("spots").and_then(Value::as_array_mut) {
                for s in spots.iter_mut().filter_map(Value::as_object_mut) {
                    s.remove("defect");
                }
            }
        }
        _ => {}
    }
    serde_json::to_string(&raw).map_err(|e| DeckError::Malformed(e.to_string()))
}

/// Every id in `wanted` answered exactly once, and nothing else.
fn covers(
    answers: &BTreeMap<String, String>,
    wanted: &BTreeSet<&str>,
    what: &str,
) -> Result<(), DeckError> {
    let given: BTreeSet<&str> = answers.keys().map(String::as_str).collect();
    if &given != wanted {
        return Err(DeckError::Invalid(format!(
            "Answer every {what}, and only those."
        )));
    }
    Ok(())
}

fn grade_sort(
    cards: &[Card],
    buckets: &[Bucket],
    r: &Responses,
) -> Result<Vec<ItemMark>, DeckError> {
    let wanted: BTreeSet<&str> = cards.iter().map(|c| c.id.as_str()).collect();
    covers(&r.placements, &wanted, "card")?;
    let bucket_ids: BTreeSet<&str> = buckets.iter().map(|b| b.id.as_str()).collect();
    let mut items = Vec::with_capacity(cards.len());
    for card in cards {
        let placed = r.placements[&card.id].as_str();
        if !bucket_ids.contains(placed) {
            return Err(invalid("Put every card in one of the boxes."));
        }
        let expected: Vec<String> = buckets
            .iter()
            .filter(|b| b.correct_card_ids.contains(&card.id))
            .map(|b| b.id.clone())
            .collect();
        items.push(ItemMark {
            id: card.id.clone(),
            correct: expected.iter().any(|b| b == placed),
            expected,
            feedback: None,
        });
    }
    Ok(items)
}

fn grade_inspection(spots: &[Spot], r: &Responses) -> Result<(Vec<ItemMark>, bool), DeckError> {
    let wanted: BTreeSet<&str> = spots.iter().map(|s| s.id.as_str()).collect();
    covers(&r.verdicts, &wanted, "spot")?;
    let mut items = Vec::with_capacity(spots.len() + 1);
    for spot in spots {
        let said_defect = match r.verdicts[&spot.id].as_str() {
            "defect" => true,
            "ok" => false,
            _ => return Err(invalid("Mark each spot OK or Defect.")),
        };
        items.push(ItemMark {
            id: spot.id.clone(),
            correct: said_defect == spot.defect,
            expected: vec![if spot.defect { "defect" } else { "ok" }.into()],
            feedback: None,
        });
    }
    let remove = match r.decision.as_deref() {
        Some("remove") => true,
        Some("proceed") => false,
        _ => return Err(invalid("Decide: take it out of service or put it to work.")),
    };
    let has_defect = spots.iter().any(|s| s.defect);
    items.push(ItemMark {
        id: "decision".into(),
        correct: remove == has_defect,
        expected: vec![if has_defect { "remove" } else { "proceed" }.into()],
        feedback: None,
    });
    Ok((items, !remove && has_defect))
}

fn grade_scenarios(scenarios: &[Scenario], r: &Responses) -> Result<Vec<ItemMark>, DeckError> {
    let wanted: BTreeSet<&str> = scenarios.iter().map(|s| s.id.as_str()).collect();
    covers(&r.choices, &wanted, "scenario")?;
    let mut items = Vec::with_capacity(scenarios.len());
    for s in scenarios {
        let picked = &r.choices[&s.id];
        let Some(choice) = s.choices.iter().find(|c| &c.id == picked) else {
            return Err(invalid("Pick one of the choices for every scenario."));
        };
        items.push(ItemMark {
            id: s.id.clone(),
            correct: choice.is_correct,
            expected: s
                .choices
                .iter()
                .filter(|c| c.is_correct)
                .map(|c| c.id.clone())
                .collect(),
            feedback: choice.feedback.clone(),
        });
    }
    Ok(items)
}

/// Refuse answers in any field but `allowed`.
fn only(r: &Responses, allowed: &[&str]) -> Result<(), DeckError> {
    let used = [
        ("placements", !r.placements.is_empty()),
        ("verdicts", !r.verdicts.is_empty()),
        ("decision", r.decision.is_some()),
        ("choices", !r.choices.is_empty()),
        ("attempts", r.attempts.is_some()),
        ("revealed", !r.revealed.is_empty()),
    ];
    if used
        .iter()
        .any(|(name, set)| *set && !allowed.contains(name))
    {
        return Err(invalid(
            "Those answers are for a different kind of activity.",
        ));
    }
    Ok(())
}

/// Grade what the learner did. The config is the stored one, with its answer key.
///
/// Errors when the responses aren't a finished run a learner could produce: a card or
/// spot left out or unknown, an unknown bucket or choice, answers for another kind.
pub fn grade_activity(config: &str, responses: &str) -> Result<ActivityGrade, DeckError> {
    let (raw, activity) = parse_config(config)?;
    let pass_mark = pass_mark(&raw)?;
    if responses.len() > MAX_RESPONSE_BYTES {
        return Err(invalid("Too many answers."));
    }
    let r: Responses = serde_json::from_str(responses)
        .map_err(|_| DeckError::Malformed("The answers are not in the expected shape.".into()))?;
    let kind = raw["kind"].as_str().unwrap_or_default().to_string();

    let (items, total, correct, score, unsafe_call) = match &activity {
        Activity::FlipReveal { cards } => {
            only(&r, &["revealed"])?;
            let wanted: BTreeSet<&str> = cards.iter().map(|c| c.id.as_str()).collect();
            let seen: BTreeSet<&str> = r.revealed.iter().map(String::as_str).collect();
            if seen != wanted || seen.len() != r.revealed.len() {
                return Err(invalid("Turn over every card."));
            }
            let n = cards.len() as u32;
            (vec![], n, n, None, false)
        }
        Activity::MatchPairs { pairs } => {
            only(&r, &["attempts"])?;
            let n = pairs.len() as u32;
            let attempts = r.attempts.unwrap_or(0);
            if n == 0 || attempts < n || attempts > MAX_MATCH_ATTEMPTS {
                return Err(invalid("That isn't a finished run of this activity."));
            }
            // Math.min(100, Math.round(pairs / attempts * 100)), as the player shows it.
            (vec![], n, n, Some(percent(n, attempts)), false)
        }
        Activity::SortBuckets { cards, buckets } => {
            only(&r, &["placements"])?;
            let items = grade_sort(cards, buckets, &r)?;
            let right = items.iter().filter(|i| i.correct).count() as u32;
            let n = items.len() as u32;
            (items, n, right, Some(percent(right, n)), false)
        }
        Activity::ScenarioCards { scenarios } => {
            only(&r, &["choices"])?;
            let items = grade_scenarios(scenarios, &r)?;
            let right = items.iter().filter(|i| i.correct).count() as u32;
            let n = items.len() as u32;
            (items, n, right, Some(percent(right, n)), false)
        }
        Activity::InspectHotspots { spots } => {
            only(&r, &["verdicts", "decision"])?;
            let (items, unsafe_call) = grade_inspection(spots, &r)?;
            let right = items.iter().filter(|i| i.correct).count() as u32;
            let n = items.len() as u32;
            // Putting equipment with a defect to work scores 0, whatever else was right.
            let score = if unsafe_call { 0 } else { percent(right, n) };
            (items, n, right, Some(score), unsafe_call)
        }
    };
    if total == 0 {
        return Err(invalid("This activity has nothing to grade."));
    }
    let passed = match (score, pass_mark) {
        (Some(s), Some(p)) => s >= p,
        _ => true,
    };
    Ok(ActivityGrade {
        kind,
        total_items: total,
        correct_count: correct,
        score,
        pass_mark,
        passed,
        unsafe_call,
        items,
    })
}

/// [`grade_activity`] with JSON out.
pub fn grade_activity_json(config: &str, responses: &str) -> Result<String, DeckError> {
    let g = grade_activity(config, responses)?;
    serde_json::to_string(&g).map_err(|e| DeckError::Malformed(e.to_string()))
}
