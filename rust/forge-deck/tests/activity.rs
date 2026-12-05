//! Activity grading. The cases in `fixtures/activity-grading.json` are shared with the
//! TypeScript grader's spec (libs/games), so the two stay identical.

use forge_deck::{grade_activity, learner_activity, pass_mark, percent};
use serde_json::{json, Value};

fn fixtures() -> Value {
    serde_json::from_str(include_str!("fixtures/activity-grading.json")).unwrap()
}

#[test]
fn shared_cases() {
    let all = fixtures();
    let cases = all["cases"].as_array().unwrap();
    assert!(cases.len() >= 20);
    for case in cases {
        let name = case["name"].as_str().unwrap();
        let config = &all["configs"][case["config"].as_str().unwrap()];
        let got = grade_activity(&config.to_string(), &case["responses"].to_string());
        if case["error"] == json!(true) {
            assert!(got.is_err(), "{name}: expected an error, got {got:?}");
            continue;
        }
        let g = got.unwrap_or_else(|e| panic!("{name}: {e}"));
        let want = &case["expect"];
        assert_eq!(json!(g.score), want["score"], "{name}: score");
        assert_eq!(json!(g.correct_count), want["correctCount"], "{name}");
        assert_eq!(json!(g.total_items), want["totalItems"], "{name}");
        assert_eq!(json!(g.passed), want["passed"], "{name}: passed");
        assert_eq!(json!(g.unsafe_call), want["unsafe"], "{name}: unsafe");
        let wrong: Vec<&str> = g
            .items
            .iter()
            .filter(|i| !i.correct)
            .map(|i| i.id.as_str())
            .collect();
        assert_eq!(json!(wrong), want["wrong"], "{name}: wrong items");
    }
}

#[test]
fn rounding_matches_javascript() {
    assert_eq!(percent(2, 3), 67);
    assert_eq!(percent(1, 8), 13); // 12.5 rounds up
    assert_eq!(percent(1, 3), 33);
    assert_eq!(percent(3, 8), 38);
    assert_eq!(percent(23, 40), 57); // 57.4999... as a double, as in the browser
    assert_eq!(percent(0, 4), 0);
    assert_eq!(percent(5, 5), 100);
    assert_eq!(percent(0, 0), 0);
    for total in 1..=60 {
        for correct in 0..=total {
            let js = (f64::from(correct) / f64::from(total) * 100.0 + 0.5).floor() as u8;
            assert_eq!(percent(correct, total), js, "{correct}/{total}");
        }
    }
}

#[test]
fn learners_do_not_get_the_answer_key() {
    let all = fixtures();
    let sort: Value =
        serde_json::from_str(&learner_activity(&all["configs"]["sort"].to_string()).unwrap())
            .unwrap();
    for b in sort["buckets"].as_array().unwrap() {
        assert_eq!(b["correctCardIds"], json!([]));
        assert!(b["label"].is_string());
    }
    assert_eq!(sort["cards"], all["configs"]["sort"]["cards"]);

    let inspect: Value =
        serde_json::from_str(&learner_activity(&all["configs"]["inspect"].to_string()).unwrap())
            .unwrap();
    for s in inspect["spots"].as_array().unwrap() {
        assert!(s.get("defect").is_none());
        assert!(s["finding"].is_string());
    }

    // Kinds whose players need their answers are unchanged.
    let scenario = &all["configs"]["scenario"];
    let same: Value =
        serde_json::from_str(&learner_activity(&scenario.to_string()).unwrap()).unwrap();
    assert_eq!(&same, scenario);
}

#[test]
fn the_learner_copy_cannot_be_graded_as_all_right() {
    // Grading always uses the stored config. A learner copy has no answer key, so a
    // client that grades against it would get nothing right.
    let all = fixtures();
    let copy = learner_activity(&all["configs"]["sort"].to_string()).unwrap();
    let g = grade_activity(
        &copy,
        &json!({"placements": {"c1": "tag", "c2": "ok", "c3": "tag"}}).to_string(),
    )
    .unwrap();
    assert_eq!(g.score, Some(0));
}

#[test]
fn pass_marks() {
    assert_eq!(pass_mark(&json!({})).unwrap(), None);
    assert_eq!(pass_mark(&json!({"passMark": null})).unwrap(), None);
    assert_eq!(pass_mark(&json!({"passMark": 0})).unwrap(), Some(0));
    assert_eq!(pass_mark(&json!({"passMark": 100})).unwrap(), Some(100));
    for bad in [json!(101), json!(-1), json!(79.5), json!("80"), json!(true)] {
        assert!(pass_mark(&json!({ "passMark": bad })).is_err(), "{bad}");
    }
}

#[test]
fn bad_configs_and_oversized_answers_are_refused() {
    assert!(grade_activity("{}", "{}").is_err());
    assert!(grade_activity(r#"{"kind":"chess"}"#, "{}").is_err());
    assert!(grade_activity("not json", "{}").is_err());
    let all = fixtures();
    let sort = all["configs"]["sort"].to_string();
    assert!(grade_activity(&sort, "not json").is_err());
    let huge = json!({ "placements": { "x".repeat(70_000): "tag" } }).to_string();
    assert!(grade_activity(&sort, &huge).is_err());
    let empty = json!({"kind": "sort_buckets", "cards": [], "buckets": []}).to_string();
    assert!(grade_activity(&empty, r#"{"placements":{}}"#).is_err());
}
