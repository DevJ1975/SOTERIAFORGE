//! Scenario format 2: milestones plus deductions, for continuous simulators such as the
//! forklift simulator. The score starts at 100; critical deductions, strike-outs and
//! impossible durations fail the run.

use forge_sim::{replay, replay_json, Action, Scenario, SimError};

/// A forklift module shape: start, three deliveries, shutdown; an inspection whose defect
/// (when the seed picks it) must be tagged out; strikes and shift-enders as deductions.
const MODULE: &str = r#"{
  "id": "forklift.m06", "format": 2, "passScore": 0,
  "steps": [
    {"id": "start", "points": 0, "required": true},
    {"id": "inspect", "points": 0, "required": true, "after": ["start"]},
    {"id": "tag-out", "points": 0, "after": ["start"]},
    {"id": "deliver-1", "points": 0, "required": true, "after": ["inspect"]},
    {"id": "deliver-2", "points": 0, "required": true, "after": ["deliver-1"]},
    {"id": "deliver-3", "points": 0, "required": true, "after": ["deliver-2"]},
    {"id": "shutdown", "points": 0, "required": true, "after": ["deliver-3"]}
  ],
  "deductions": [
    {"id": "no_horn", "points": 10},
    {"id": "struck_object", "points": 5},
    {"id": "time_up", "points": 0},
    {"id": "struck_pedestrian", "points": 0, "critical": true}
  ],
  "faults": [
    {"id": "defect", "requires": ["tag-out"], "weight": 7},
    {"id": "sound", "requires": [], "weight": 3}
  ],
  "maxDeductions": 3,
  "minDurationMs": 30000
}"#;

fn scenario() -> Scenario {
    serde_json::from_str(MODULE).unwrap()
}

fn log(steps: &[(u64, &str)]) -> Vec<Action> {
    steps
        .iter()
        .map(|(t, s)| Action {
            t: *t,
            step: (*s).to_string(),
        })
        .collect()
}

/// A seed whose run has the given fault.
fn seed_for(fault: &str) -> u64 {
    let s = scenario();
    (0..1000u64)
        .find(|seed| s.fault_for(*seed).map(|f| f.id.as_str()) == Some(fault))
        .expect("some seed picks every fault")
}

const CLEAN: [(u64, &str); 6] = [
    (0, "start"),
    (9_000, "inspect"),
    (40_000, "deliver-1"),
    (80_000, "deliver-2"),
    (120_000, "deliver-3"),
    (140_000, "shutdown"),
];

#[test]
fn a_clean_run_scores_100_and_passes() {
    let o = replay(&scenario(), seed_for("sound"), &log(&CLEAN)).unwrap();
    assert_eq!((o.score, o.passed), (100, true));
    assert_eq!(o.fault_id.as_deref(), Some("sound"));
    assert!(o.deductions.is_empty() && o.critical.is_none());
}

#[test]
fn deductions_cost_their_points_every_time() {
    let mut l = log(&CLEAN);
    l.insert(
        3,
        Action {
            t: 50_000,
            step: "no_horn".into(),
        },
    );
    l.insert(
        4,
        Action {
            t: 60_000,
            step: "struck_object".into(),
        },
    );
    let o = replay(&scenario(), seed_for("sound"), &l).unwrap();
    assert_eq!((o.score, o.deduction_points, o.strikes), (85, 15, 2));
    assert!(o.passed, "two strikes of three, every milestone reached");
    assert_eq!(o.deductions[0].id, "no_horn");
    assert_eq!(o.deductions[0].t, 50_000);
}

#[test]
fn the_strike_limit_fails_the_run() {
    let mut l = log(&CLEAN[..3]);
    for t in [41_000, 42_000, 43_000] {
        l.push(Action {
            t,
            step: "no_horn".into(),
        });
    }
    let o = replay(&scenario(), seed_for("sound"), &l).unwrap();
    assert!(o.struck_out && !o.passed);
    assert_eq!(o.score, 70);
}

#[test]
fn zero_point_deductions_are_not_strikes() {
    let mut l = log(&CLEAN);
    l.push(Action {
        t: 150_000,
        step: "time_up".into(),
    });
    let o = replay(&scenario(), seed_for("sound"), &l).unwrap();
    assert_eq!(o.strikes, 0);
}

#[test]
fn a_critical_deduction_fails_even_a_complete_run() {
    let mut l = log(&CLEAN);
    l.insert(
        2,
        Action {
            t: 20_000,
            step: "struck_pedestrian".into(),
        },
    );
    let o = replay(&scenario(), seed_for("sound"), &l).unwrap();
    assert_eq!(o.critical.as_deref(), Some("struck_pedestrian"));
    assert_eq!(o.score, 100);
    assert!(!o.passed);
}

#[test]
fn the_seeded_defect_must_be_tagged_out() {
    let seed = seed_for("defect");
    let o = replay(&scenario(), seed, &log(&CLEAN)).unwrap();
    assert_eq!(o.missed_required, vec!["tag-out".to_string()]);
    assert!(!o.passed);

    let mut l = log(&CLEAN);
    l.insert(
        1,
        Action {
            t: 5_000,
            step: "tag-out".into(),
        },
    );
    assert!(replay(&scenario(), seed, &l).unwrap().passed);
}

#[test]
fn a_run_faster_than_possible_fails() {
    let quick = log(&[
        (0, "start"),
        (1_000, "inspect"),
        (2_000, "deliver-1"),
        (3_000, "deliver-2"),
        (4_000, "deliver-3"),
        (5_000, "shutdown"),
    ]);
    let o = replay(&scenario(), seed_for("sound"), &quick).unwrap();
    assert!(o.too_fast && !o.passed);
}

#[test]
fn a_skipped_milestone_fails_and_an_unknown_id_is_a_bad_log() {
    let o = replay(
        &scenario(),
        seed_for("sound"),
        &log(&[(0, "start"), (90_000, "shutdown")]),
    )
    .unwrap();
    assert!(!o.passed);
    assert!(o.missed_required.contains(&"deliver-1".to_string()));

    let err = replay(&scenario(), 1, &log(&[(0, "start"), (1, "made_up")])).unwrap_err();
    assert!(matches!(err, SimError::BadLog(_)));
}

#[test]
fn weights_pick_faults_in_proportion() {
    let s = scenario();
    let defects = (0..10_000u64)
        .filter(|seed| s.fault_for(*seed).unwrap().id == "defect")
        .count();
    assert!((6_700..7_300).contains(&defects), "{defects} of 10000");
}

#[test]
fn unit_weights_pick_exactly_as_format_1_did() {
    // Format 1 drew `below(count)`; with every weight 1 the weighted walk lands on the
    // same index, so recorded format 1 logs replay unchanged.
    let s: Scenario = serde_json::from_str(
        r#"{"id":"f","format":1,"passScore":0,"steps":[{"id":"a","points":1}],
            "faults":[{"id":"x","requires":[]},{"id":"y","requires":[]},{"id":"z","requires":[]}]}"#,
    )
    .unwrap();
    for seed in 0..500u64 {
        let old = forge_sim::Rng::new(seed).below(3);
        let new = s
            .faults
            .iter()
            .position(|f| Some(f) == s.fault_for(seed))
            .unwrap() as u64;
        assert_eq!(old, new, "seed {seed}");
    }
}

#[test]
fn format_2_fields_are_refused_in_format_1_and_ids_are_shared() {
    for (json, why) in [
        (
            r#"{"id":"s","format":1,"passScore":0,"steps":[{"id":"a","points":1}],"deductions":[{"id":"d","points":1}]}"#,
            "format 2",
        ),
        (
            r#"{"id":"s","format":1,"passScore":0,"steps":[{"id":"a","points":1}],"faults":[{"id":"f","requires":[],"weight":2}]}"#,
            "format 2",
        ),
        (
            r#"{"id":"s","format":2,"passScore":0,"steps":[{"id":"a","points":0}],"deductions":[{"id":"a","points":1}]}"#,
            "used twice",
        ),
        (
            r#"{"id":"s","format":2,"passScore":0,"steps":[{"id":"a","points":0}],"deductions":[{"id":"d","points":101}]}"#,
            "more than 100",
        ),
        (
            r#"{"id":"s","format":2,"passScore":0,"steps":[{"id":"a","points":0}],"faults":[{"id":"f","requires":[],"weight":0}]}"#,
            "weight",
        ),
    ] {
        let err = forge_sim::validate_scenario_json(json).unwrap_err();
        assert!(err.to_string().contains(why), "{json}: {err}");
    }
}

#[test]
fn the_json_outcome_carries_the_deductions() {
    let mut l = log(&CLEAN);
    l.insert(
        3,
        Action {
            t: 50_000,
            step: "no_horn".into(),
        },
    );
    let out = replay_json(
        MODULE,
        &seed_for("sound").to_string(),
        &serde_json::to_string(&l).unwrap(),
    )
    .unwrap();
    let v: serde_json::Value = serde_json::from_str(&out).unwrap();
    assert_eq!(v["score"], 90);
    assert_eq!(v["deductions"][0]["id"], "no_horn");
    assert_eq!(v["strikes"], 1);
    assert_eq!(v["tooFast"], false);
}
