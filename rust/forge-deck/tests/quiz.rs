//! Quiz grading. The cases in `fixtures/quiz-grading.json` are shared with the Python
//! fallback (backend/tests/test_grading.py) and the TypeScript copy
//! (libs/shared quiz-grading.spec.ts), so all three stay identical.

use forge_deck::{grade_quiz_json, quiz_answer_correct_json, quiz_percent};
use serde_json::{json, Value};

fn fixtures() -> Value {
    serde_json::from_str(include_str!("fixtures/quiz-grading.json")).unwrap()
}

#[test]
fn shared_cases() {
    let all = fixtures();
    let cases = all["cases"].as_array().unwrap();
    assert!(cases.len() >= 30);
    for case in cases {
        let name = case["name"].as_str().unwrap();
        let questions = &all["quizzes"][case["quiz"].as_str().unwrap()];
        assert!(questions.is_array(), "{name}: no such quiz");
        let got = grade_quiz_json(
            &questions.to_string(),
            &case["responses"].to_string(),
            case["passThreshold"].as_i64().unwrap(),
        );
        if case["error"] == json!(true) {
            assert!(got.is_err(), "{name}: expected an error, got {got:?}");
            continue;
        }
        let g: Value =
            serde_json::from_str(&got.unwrap_or_else(|e| panic!("{name}: {e}"))).unwrap();
        let want = &case["expect"];
        for field in ["earnedPoints", "totalPoints", "scorePct", "passed"] {
            assert_eq!(g[field], want[field], "{name}: {field}");
        }
        let wrong: Vec<&Value> = g["perQuestion"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|m| m["correct"] == json!(false))
            .map(|m| &m["questionId"])
            .collect();
        assert_eq!(json!(wrong), want["wrong"], "{name}: wrong questions");
        // Every question is marked, in the quiz's order, with its points when right.
        let marks = g["perQuestion"].as_array().unwrap();
        let qs = questions.as_array().unwrap();
        assert_eq!(marks.len(), qs.len(), "{name}");
        for (m, q) in marks.iter().zip(qs) {
            assert_eq!(m["questionId"], q["id"], "{name}");
            let points = if m["correct"] == json!(true) {
                q["points"].clone()
            } else {
                json!(0)
            };
            assert_eq!(m["awardedPoints"], points, "{name}");
        }
    }
}

#[test]
fn rounding_is_exact_halves_up() {
    assert_eq!(quiz_percent(23, 40), 58);
    assert_eq!(quiz_percent(1, 8), 13);
    assert_eq!(quiz_percent(2, 3), 67);
    assert_eq!(quiz_percent(1, 3), 33);
    assert_eq!(quiz_percent(0, 0), 0);
    assert_eq!(quiz_percent(5, 5), 100);
    assert_eq!(quiz_percent(9, 5), 100);
    for total in 1..=400u64 {
        for earned in 0..=total {
            // The server's long-standing formula (int(earned * 100 / total + 0.5)).
            let python = (earned as f64 * 100.0 / total as f64 + 0.5).floor() as u8;
            assert_eq!(quiz_percent(earned, total), python, "{earned}/{total}");
        }
    }
}

#[test]
fn one_answer_at_a_time() {
    let q = json!({"id": "m", "type": "mcq", "prompt": "Pick A", "points": 1,
        "options": [{"id": "a", "text": "A", "isCorrect": true}, {"id": "b", "text": "B"}]});
    let yes = json!({"questionId": "m", "selectedOptionIds": ["a"]});
    let no = json!({"questionId": "m", "selectedOptionIds": ["b"]});
    assert!(quiz_answer_correct_json(&q.to_string(), &yes.to_string()).unwrap());
    assert!(!quiz_answer_correct_json(&q.to_string(), &no.to_string()).unwrap());
    assert!(quiz_answer_correct_json("{}", &yes.to_string()).is_err());
    assert!(quiz_answer_correct_json(&q.to_string(), "[]").is_err());
}

#[test]
fn bad_input_is_refused() {
    let all = fixtures();
    let basic = all["quizzes"]["basic"].to_string();
    assert!(grade_quiz_json("not json", "[]", 70).is_err());
    assert!(grade_quiz_json("{}", "[]", 70).is_err());
    assert!(grade_quiz_json(&basic, "not json", 70).is_err());
    assert!(grade_quiz_json(&basic, r#"[{"selectedOptionIds": ["a"]}]"#, 70).is_err());
    let huge = json!([{"questionId": "m", "text": "x".repeat(9_000_000)}]).to_string();
    assert!(grade_quiz_json(&basic, &huge, 70).is_err());
    let many: Vec<Value> = (0..501)
        .map(|i| json!({"id": format!("q{i}"), "type": "mcq", "points": 1}))
        .collect();
    assert!(grade_quiz_json(&json!(many).to_string(), "[]", 70).is_err());
    let long_id = json!([{"id": "x".repeat(101), "type": "mcq"}]).to_string();
    assert!(grade_quiz_json(&long_id, "[]", 70).is_err());
}
