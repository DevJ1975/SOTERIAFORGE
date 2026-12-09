use std::collections::HashSet;

use forge_sync::*;
use serde_json::json;

const LESSON: &str = "6f1c2a9e-1b2c-4d3e-8f90-0a1b2c3d4e5f";
const OTHER: &str = "0b1c2a9e-1b2c-4d3e-8f90-0a1b2c3d4e5f";
const NOW: i64 = 1_765_000_000_000;
const MIN: i64 = 60_000;
const DAY: i64 = 24 * 60 * MIN;

fn id(n: u32) -> String {
    format!("00000000-0000-4000-8000-{n:012}")
}

fn item(n: u32, kind: Kind, at: i64, payload: serde_json::Value) -> SyncItem {
    SyncItem {
        id: id(n),
        kind,
        lesson_id: LESSON.into(),
        recorded_at: at,
        payload,
    }
}

fn ids(outcomes: &[Outcome]) -> Vec<(&str, &'static str)> {
    outcomes
        .iter()
        .map(|o| {
            let s = match o {
                Outcome::Accept { .. } => "accept",
                Outcome::Duplicate { .. } => "duplicate",
                Outcome::Reject { .. } => "reject",
            };
            (o.id(), s)
        })
        .collect()
}

#[test]
fn a_resend_and_a_repeat_in_the_batch_count_once() {
    let a = item(1, Kind::Completion, NOW - MIN, json!({}));
    let b = item(2, Kind::Progress, NOW - MIN, json!({"percent": 40}));
    let seen: HashSet<String> = [id(1)].into();
    let out = plan_batch(&[a, b.clone(), b], &seen, NOW, &Policy::default());
    assert_eq!(
        ids(&out),
        vec![
            (id(1).as_str(), "duplicate"),
            (id(2).as_str(), "accept"),
            (id(2).as_str(), "duplicate")
        ]
    );
}

#[test]
fn ids_compare_without_case() {
    let mut a = item(1, Kind::Completion, NOW, json!({}));
    a.id = a.id.to_uppercase();
    let seen: HashSet<String> = [id(1)].into();
    assert!(matches!(
        plan_batch(&[a], &seen, NOW, &Policy::default())[0],
        Outcome::Duplicate { .. }
    ));
}

#[test]
fn payloads_must_match_their_kind() {
    let p = Policy::default();
    let bad = [
        item(1, Kind::Progress, NOW, json!({"percent": 101})),
        item(2, Kind::Progress, NOW, json!({})),
        item(3, Kind::Completion, NOW, json!({"score": -1})),
        item(4, Kind::Bookmark, NOW, json!({"position": "3"})),
        item(5, Kind::Completion, NOW, json!({"score": 80, "xp": 9999})),
    ];
    for b in &bad {
        assert_eq!(validate(b, NOW, &p), Err(Reject::BadPayload), "{b:?}");
    }
    assert!(validate(&item(6, Kind::Completion, NOW, json!(null)), NOW, &p).is_ok());
    assert!(validate(
        &item(7, Kind::Completion, NOW, json!({"score": 85})),
        NOW,
        &p
    )
    .is_ok());
}

#[test]
fn ids_must_be_uuids() {
    let mut a = item(1, Kind::Completion, NOW, json!({}));
    a.id = "1".into();
    assert_eq!(validate(&a, NOW, &Policy::default()), Err(Reject::BadId));
    let mut b = item(2, Kind::Completion, NOW, json!({}));
    b.lesson_id = "../etc".into();
    assert_eq!(
        validate(&b, NOW, &Policy::default()),
        Err(Reject::BadLessonId)
    );
}

#[test]
fn a_clock_far_ahead_is_refused_and_old_items_are_flagged_not_dropped() {
    let p = Policy::default();
    assert_eq!(
        validate(
            &item(1, Kind::Completion, NOW + 10 * MIN, json!({})),
            NOW,
            &p
        ),
        Err(Reject::ClockAhead)
    );
    assert_eq!(
        validate(
            &item(2, Kind::Completion, NOW + 2 * MIN, json!({})),
            NOW,
            &p
        ),
        Ok(vec![])
    );
    assert_eq!(
        validate(
            &item(3, Kind::Completion, NOW - 20 * DAY, json!({})),
            NOW,
            &p
        ),
        Ok(vec![Flag::Stale])
    );
}

#[test]
fn an_oversized_batch_is_refused_whole() {
    let items: Vec<_> = (0..=MAX_BATCH as u32)
        .map(|n| item(n, Kind::Completion, NOW, json!({})))
        .collect();
    let out = plan_batch(&items, &HashSet::new(), NOW, &Policy::default());
    assert!(out.iter().all(|o| matches!(
        o,
        Outcome::Reject {
            code: Reject::BatchTooLarge,
            ..
        }
    )));
}

#[test]
fn merging_keeps_furthest_progress_first_completion_and_latest_bookmark() {
    let items = [
        item(1, Kind::Progress, NOW - 5 * MIN, json!({"percent": 60})),
        item(2, Kind::Progress, NOW - 4 * MIN, json!({"percent": 30})),
        item(3, Kind::Completion, NOW - 2 * MIN, json!({"score": 90})),
        item(4, Kind::Completion, NOW - 3 * MIN, json!({"score": 70})),
        item(5, Kind::Bookmark, NOW - MIN, json!({"position": 7})),
        item(6, Kind::Bookmark, NOW - 9 * MIN, json!({"position": 2})),
    ];
    let forward = items
        .iter()
        .fold(LessonState::default(), |s, i| merge(&s, i));
    let backward = items
        .iter()
        .rev()
        .fold(LessonState::default(), |s, i| merge(&s, i));
    let twice = items
        .iter()
        .chain(items.iter())
        .fold(LessonState::default(), |s, i| merge(&s, i));
    let expected = LessonState {
        percent: 100,
        completed_at: Some(NOW - 3 * MIN),
        score: Some(70),
        position: Some(7),
        position_at: Some(NOW - MIN),
    };
    assert_eq!(forward, expected);
    assert_eq!(backward, expected);
    assert_eq!(twice, expected);
}

#[test]
fn compacting_keeps_one_item_per_kind_and_lesson_in_order() {
    let mut other = item(9, Kind::Progress, NOW, json!({"percent": 10}));
    other.lesson_id = OTHER.into();
    let items = vec![
        item(1, Kind::Progress, NOW - 5 * MIN, json!({"percent": 20})),
        item(2, Kind::Bookmark, NOW - 4 * MIN, json!({"position": 1})),
        item(3, Kind::Progress, NOW - 3 * MIN, json!({"percent": 80})),
        other,
        item(4, Kind::Bookmark, NOW - 2 * MIN, json!({"position": 5})),
        item(5, Kind::Completion, NOW - MIN, json!({})),
    ];
    let kept: Vec<String> = compact(&items).into_iter().map(|i| i.id).collect();
    assert_eq!(kept, vec![id(3), id(9), id(4), id(5)]);
    // Compacting first gives the same server state as sending everything.
    let all = items
        .iter()
        .fold(LessonState::default(), |s, i| merge(&s, i));
    let some = compact(&items)
        .iter()
        .filter(|i| i.lesson_id == LESSON)
        .fold(LessonState::default(), |s, i| merge(&s, i));
    let all_lesson = items
        .iter()
        .filter(|i| i.lesson_id == LESSON)
        .fold(LessonState::default(), |s, i| merge(&s, i));
    assert_eq!(some, all_lesson);
    assert_eq!(all.percent, 100);
}

#[test]
fn retries_back_off_to_ten_minutes() {
    assert_eq!(retry_delay_ms(1), 2_000);
    assert_eq!(retry_delay_ms(2), 4_000);
    assert_eq!(retry_delay_ms(5), 32_000);
    assert_eq!(retry_delay_ms(40), 600_000);
    assert_eq!(retry_delay_ms(0), 2_000);
}

#[test]
fn json_batch_rejects_a_malformed_item_without_failing_the_rest() {
    let input = json!({
        "items": [
            {"id": id(1), "kind": "completion", "lessonId": LESSON, "recordedAt": NOW, "payload": {}},
            {"id": id(2), "kind": "teleport", "lessonId": LESSON, "recordedAt": NOW},
            {"id": id(3), "kind": "progress", "lessonId": LESSON, "recordedAt": NOW, "payload": {"percent": 50}},
        ],
        "seen": [id(3).to_uppercase()],
        "nowMs": NOW,
    });
    let out: serde_json::Value =
        serde_json::from_str(&plan_batch_json(&input.to_string()).unwrap()).unwrap();
    let statuses: Vec<&str> = out
        .as_array()
        .unwrap()
        .iter()
        .map(|o| o["status"].as_str().unwrap())
        .collect();
    assert_eq!(statuses, ["accept", "reject", "duplicate"]);
    assert_eq!(out[1]["code"], "badPayload");
    assert_eq!(out[1]["id"], id(2));
}

#[test]
fn json_merge_starts_from_null() {
    let item = json!({"id": id(1), "kind": "progress", "lessonId": LESSON, "recordedAt": NOW, "payload": {"percent": 40}});
    let s: serde_json::Value =
        serde_json::from_str(&merge_json("null", &item.to_string()).unwrap()).unwrap();
    assert_eq!(s["percent"], 40);
    assert!(s["completedAt"].is_null());
}

#[test]
fn an_envelope_opens_only_for_its_learner_and_key() {
    let key = [7u8; 32];
    let nonce = [1u8; 12];
    let sealed = seal(&key, &nonce, "learner-a", b"{\"kind\":\"completion\"}").unwrap();
    assert!(sealed.starts_with(ENVELOPE_PREFIX));
    assert!(!sealed.contains("completion"));
    assert_eq!(
        open(&key, "learner-a", &sealed).unwrap(),
        b"{\"kind\":\"completion\"}"
    );
    assert_eq!(
        open(&key, "learner-b", &sealed),
        Err(EnvelopeError::CannotOpen)
    );
    assert_eq!(
        open(&[8u8; 32], "learner-a", &sealed),
        Err(EnvelopeError::CannotOpen)
    );
    let mut tampered = sealed.clone();
    tampered.pop();
    tampered.push(if sealed.ends_with('A') { 'B' } else { 'A' });
    assert_eq!(
        open(&key, "learner-a", &tampered),
        Err(EnvelopeError::CannotOpen)
    );
    assert_eq!(
        seal(&key[..16], &nonce, "a", b"x"),
        Err(EnvelopeError::BadKey)
    );
}
