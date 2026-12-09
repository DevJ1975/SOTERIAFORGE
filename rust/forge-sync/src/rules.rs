use std::collections::{HashMap, HashSet};

use serde::{Deserialize, Serialize};
use serde_json::Value;

/// Most items one batch may carry; the app sends a longer queue in several batches.
pub const MAX_BATCH: usize = 200;
/// Largest JSON payload of one item, in bytes.
pub const MAX_PAYLOAD_BYTES: usize = 16 * 1024;

/// What a queued item records.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum Kind {
    /// "Mark as complete" on a lesson. Payload: `{ "score"?: 0..=100 }`.
    Completion,
    /// How far through a lesson the learner got. Payload: `{ "percent": 0..=100 }`.
    Progress,
    /// Where the learner left off. Payload: `{ "position": slide index }`.
    Bookmark,
}

/// One piece of offline work, as the device queued it.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SyncItem {
    /// Made on the device (a UUID). The same id sent twice is the same item.
    pub id: String,
    pub kind: Kind,
    pub lesson_id: String,
    /// When it happened, by the device's clock.
    pub recorded_at: i64,
    #[serde(default)]
    pub payload: Value,
}

/// How long a queued item may wait, and how far ahead of the server a device clock may be.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", default)]
pub struct Policy {
    /// Items recorded longer ago than this are kept but flagged for an admin to review.
    pub max_age_ms: i64,
    /// Items "recorded" further in the future than this are refused (a wrong clock).
    pub max_clock_ahead_ms: i64,
}

impl Default for Policy {
    fn default() -> Self {
        Policy {
            max_age_ms: 14 * 24 * 60 * 60 * 1000,
            max_clock_ahead_ms: 5 * 60 * 1000,
        }
    }
}

/// Why an item can't be accepted. The `code` is stable; the app shows its own words.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum Reject {
    BadId,
    BadLessonId,
    BadPayload,
    PayloadTooLarge,
    ClockAhead,
    BatchTooLarge,
}

impl Reject {
    pub fn message(self) -> &'static str {
        match self {
            Reject::BadId => "The item id must be a UUID.",
            Reject::BadLessonId => "The lesson id must be a UUID.",
            Reject::BadPayload => "The item's details don't match its kind.",
            Reject::PayloadTooLarge => "The item is too large.",
            Reject::ClockAhead => "The device clock is ahead; the item was recorded in the future.",
            Reject::BatchTooLarge => "Too many items in one batch.",
        }
    }
}

/// Something about an accepted item an admin may want to look at.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum Flag {
    /// Recorded longer ago than the policy allows (offline for a long time, or a wrong clock).
    Stale,
}

/// The decision for one item of a batch.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", tag = "status")]
pub enum Outcome {
    /// Apply it. `flags` are for review only; they don't stop it counting.
    Accept {
        id: String,
        #[serde(skip_serializing_if = "Vec::is_empty", default)]
        flags: Vec<Flag>,
    },
    /// Already received (earlier, or earlier in this batch): the app can drop it.
    Duplicate { id: String },
    /// Never valid: the app drops it and keeps a note.
    Reject {
        id: String,
        code: Reject,
        message: String,
    },
}

impl Outcome {
    pub fn id(&self) -> &str {
        match self {
            Outcome::Accept { id, .. } | Outcome::Duplicate { id } | Outcome::Reject { id, .. } => {
                id
            }
        }
    }
}

fn reject(id: &str, code: Reject) -> Outcome {
    Outcome::Reject {
        id: id.to_string(),
        code,
        message: code.message().to_string(),
    }
}

/// True for a UUID in its usual 8-4-4-4-12 hex form (any version, either case).
pub fn is_uuid(s: &str) -> bool {
    let b = s.as_bytes();
    if b.len() != 36 {
        return false;
    }
    b.iter().enumerate().all(|(i, c)| match i {
        8 | 13 | 18 | 23 => *c == b'-',
        _ => c.is_ascii_hexdigit(),
    })
}

fn percent(v: &Value) -> Option<u8> {
    v.as_u64().filter(|n| *n <= 100).map(|n| n as u8)
}

fn payload_ok(kind: Kind, p: &Value) -> bool {
    let Some(obj) = p.as_object() else {
        return kind == Kind::Completion && p.is_null();
    };
    let only = |keys: &[&str]| obj.keys().all(|k| keys.contains(&k.as_str()));
    match kind {
        Kind::Completion => {
            only(&["score"]) && obj.get("score").is_none_or(|s| percent(s).is_some())
        }
        Kind::Progress => only(&["percent"]) && obj.get("percent").and_then(percent).is_some(),
        Kind::Bookmark => {
            only(&["position"])
                && obj
                    .get("position")
                    .and_then(Value::as_u64)
                    .is_some_and(|n| n <= 10_000)
        }
    }
}

/// Check one item on its own. `Ok(flags)` when it may be applied.
pub fn validate(item: &SyncItem, now_ms: i64, policy: &Policy) -> Result<Vec<Flag>, Reject> {
    if !is_uuid(&item.id) {
        return Err(Reject::BadId);
    }
    if !is_uuid(&item.lesson_id) {
        return Err(Reject::BadLessonId);
    }
    if serde_json::to_vec(&item.payload).map_or(true, |v| v.len() > MAX_PAYLOAD_BYTES) {
        return Err(Reject::PayloadTooLarge);
    }
    if !payload_ok(item.kind, &item.payload) {
        return Err(Reject::BadPayload);
    }
    if item.recorded_at > now_ms.saturating_add(policy.max_clock_ahead_ms) {
        return Err(Reject::ClockAhead);
    }
    let mut flags = Vec::new();
    if item.recorded_at < now_ms.saturating_sub(policy.max_age_ms) {
        flags.push(Flag::Stale);
    }
    Ok(flags)
}

/// Decide every item of a batch, in order. `seen` holds the ids the server already has
/// (from earlier batches). An id repeated within the batch counts once.
pub fn plan_batch(
    items: &[SyncItem],
    seen: &HashSet<String>,
    now_ms: i64,
    policy: &Policy,
) -> Vec<Outcome> {
    if items.len() > MAX_BATCH {
        return items
            .iter()
            .map(|i| reject(&i.id, Reject::BatchTooLarge))
            .collect();
    }
    let mut taken: HashSet<String> = HashSet::new();
    items
        .iter()
        .map(|item| {
            let id = item.id.to_ascii_lowercase();
            if seen.contains(&id) || taken.contains(&id) {
                return Outcome::Duplicate {
                    id: item.id.clone(),
                };
            }
            match validate(item, now_ms, policy) {
                Ok(flags) => {
                    taken.insert(id);
                    Outcome::Accept {
                        id: item.id.clone(),
                        flags,
                    }
                }
                Err(code) => reject(&item.id, code),
            }
        })
        .collect()
}

/// What the server keeps for one learner and lesson, combined from every item.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", default)]
pub struct LessonState {
    /// Furthest progress reached (0..=100).
    pub percent: u8,
    /// First time it was completed.
    pub completed_at: Option<i64>,
    /// Score given with that first completion.
    pub score: Option<u8>,
    /// Where the learner left off, and when that was recorded.
    pub position: Option<u32>,
    pub position_at: Option<i64>,
}

/// Fold an accepted item into a lesson's state. Order doesn't matter: applying the same
/// items in any order, or any item twice, gives the same state.
pub fn merge(state: &LessonState, item: &SyncItem) -> LessonState {
    let mut next = state.clone();
    match item.kind {
        Kind::Progress => {
            if let Some(p) = item.payload.get("percent").and_then(percent) {
                next.percent = next.percent.max(p);
            }
        }
        Kind::Completion => {
            let score = item.payload.get("score").and_then(percent);
            let earlier = next.completed_at.is_none_or(|t| item.recorded_at < t);
            if earlier {
                next.completed_at = Some(item.recorded_at);
                next.score = score;
            }
            next.percent = 100;
        }
        Kind::Bookmark => {
            if let Some(pos) = item.payload.get("position").and_then(Value::as_u64) {
                let later = next.position_at.is_none_or(|t| item.recorded_at >= t);
                if later {
                    next.position = Some(pos as u32);
                    next.position_at = Some(item.recorded_at);
                }
            }
        }
    }
    next
}

/// Shrink a queue before sending, without changing what it means: for each lesson keep
/// the earliest completion, the furthest progress and the latest bookmark. The result
/// keeps the original order of the items it keeps.
pub fn compact(items: &[SyncItem]) -> Vec<SyncItem> {
    let mut best: HashMap<(Kind, &str), usize> = HashMap::new();
    for (i, item) in items.iter().enumerate() {
        let key = (item.kind, item.lesson_id.as_str());
        let Some(&j) = best.get(&key) else {
            best.insert(key, i);
            continue;
        };
        let current = &items[j];
        let better = match item.kind {
            Kind::Completion => item.recorded_at < current.recorded_at,
            Kind::Progress => {
                let p = |x: &SyncItem| x.payload.get("percent").and_then(percent).unwrap_or(0);
                p(item) > p(current)
            }
            Kind::Bookmark => item.recorded_at >= current.recorded_at,
        };
        if better {
            best.insert(key, i);
        }
    }
    let keep: HashSet<usize> = best.into_values().collect();
    items
        .iter()
        .enumerate()
        .filter(|(i, _)| keep.contains(i))
        .map(|(_, item)| item.clone())
        .collect()
}

/// How long to wait before the `attempt`-th retry (1 = first retry) of a failed send:
/// 2 s doubling to at most 10 minutes. Sending also happens at once when the
/// connection comes back, whatever the wait.
pub fn retry_delay_ms(attempt: u32) -> u64 {
    const BASE: u64 = 2_000;
    const MAX: u64 = 10 * 60 * 1000;
    BASE.saturating_mul(1u64 << attempt.saturating_sub(1).min(20))
        .min(MAX)
}

// --- JSON entry points (Python and WebAssembly) ------------------------------------

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct BatchInput {
    items: Vec<Value>,
    #[serde(default)]
    seen: Vec<String>,
    now_ms: i64,
    #[serde(default)]
    policy: Policy,
}

/// `plan_batch` over JSON: `{"items": [...], "seen": [ids], "nowMs": n, "policy"?: {...}}`
/// to a JSON array of outcomes. An item that doesn't parse is rejected (`badPayload`)
/// rather than failing the batch.
pub fn plan_batch_json(input: &str) -> Result<String, String> {
    let input: BatchInput = serde_json::from_str(input).map_err(|e| format!("Bad batch: {e}"))?;
    let seen: HashSet<String> = input.seen.iter().map(|s| s.to_ascii_lowercase()).collect();
    if input.items.len() > MAX_BATCH {
        let out: Vec<Outcome> = input
            .items
            .iter()
            .map(|v| {
                reject(
                    v.get("id").and_then(Value::as_str).unwrap_or(""),
                    Reject::BatchTooLarge,
                )
            })
            .collect();
        return Ok(serde_json::to_string(&out).expect("outcomes serialize"));
    }
    // Parse each item on its own so one bad item doesn't hide the others.
    let mut parsed = Vec::with_capacity(input.items.len());
    let mut bad: HashMap<usize, Outcome> = HashMap::new();
    for (i, v) in input.items.into_iter().enumerate() {
        let id = v
            .get("id")
            .and_then(Value::as_str)
            .unwrap_or("")
            .to_string();
        match serde_json::from_value::<SyncItem>(v) {
            Ok(item) => parsed.push((i, item)),
            Err(_) => {
                bad.insert(i, reject(&id, Reject::BadPayload));
            }
        }
    }
    let items: Vec<SyncItem> = parsed.iter().map(|(_, it)| it.clone()).collect();
    let mut planned = plan_batch(&items, &seen, input.now_ms, &input.policy).into_iter();
    let total = parsed.len() + bad.len();
    let mut out = Vec::with_capacity(total);
    for i in 0..total {
        match bad.remove(&i) {
            Some(o) => out.push(o),
            None => out.push(planned.next().expect("one outcome per parsed item")),
        }
    }
    Ok(serde_json::to_string(&out).expect("outcomes serialize"))
}

/// `merge` over JSON: a lesson state (or `null`) and an item, to the new state.
pub fn merge_json(state: &str, item: &str) -> Result<String, String> {
    let state: Option<LessonState> =
        serde_json::from_str(state).map_err(|e| format!("Bad state: {e}"))?;
    let item: SyncItem = serde_json::from_str(item).map_err(|e| format!("Bad item: {e}"))?;
    let next = merge(&state.unwrap_or_default(), &item);
    Ok(serde_json::to_string(&next).expect("state serializes"))
}

/// `compact` over JSON: an array of items to the shorter array.
pub fn compact_json(items: &str) -> Result<String, String> {
    let items: Vec<SyncItem> =
        serde_json::from_str(items).map_err(|e| format!("Bad queue: {e}"))?;
    Ok(serde_json::to_string(&compact(&items)).expect("items serialize"))
}
