use forge_deck::{
    check, grade, grade_json, learner_deck, learner_json, parse, stats, CheckContext, Severity,
};
use serde_json::json;

fn deck(question: serde_json::Value) -> serde_json::Value {
    json!({
        "format": 1,
        "slides": [
            {"id": "s1", "title": "Before you drive", "notes": "Ask about last week's near miss.",
             "blocks": [question]},
            {"id": "s2", "title": "Draft slide", "hidden": true,
             "blocks": [{"type": "question", "id": "hq", "prompt": "Hidden?",
                         "choices": [{"id": "a", "text": "Yes"}, {"id": "b", "text": "No"}],
                         "correct": ["a"]}]}
        ]
    })
}

fn horn() -> serde_json::Value {
    json!({"type": "question", "id": "q1", "prompt": "What do you check first?",
           "choices": [{"id": "a", "text": "The horn"}, {"id": "b", "text": "The radio"}],
           "correct": ["a"], "explain": "The horn warns people you are coming.", "xp": 20})
}

fn codes(d: serde_json::Value) -> Vec<(Severity, &'static str)> {
    let d = parse(&d.to_string()).expect("parses");
    check(&d, &CheckContext::default())
        .into_iter()
        .map(|i| (i.severity, i.code))
        .collect()
}

fn ids(v: &[&str]) -> Vec<String> {
    v.iter().map(|s| s.to_string()).collect()
}

#[test]
fn a_finished_question_has_no_issues_and_counts_in_stats() {
    assert_eq!(codes(deck(horn())), vec![]);
    let d = parse(&deck(horn()).to_string()).unwrap();
    assert_eq!(stats(&d).questions, 1);
}

#[test]
fn xp_defaults_to_ten_and_is_capped() {
    let mut q = horn();
    q.as_object_mut().unwrap().remove("xp");
    let d = parse(&deck(q).to_string()).unwrap();
    assert!(serde_json::to_string(&d).unwrap().contains("\"xp\":10"));
    let mut q = horn();
    q["xp"] = json!(101);
    assert!(parse(&deck(q).to_string()).is_err());
}

#[test]
fn right_answers_must_be_choices_and_one_answer_means_one() {
    let mut q = horn();
    q["correct"] = json!(["z"]);
    assert!(parse(&deck(q).to_string()).is_err());
    let mut q = horn();
    q["correct"] = json!(["a", "b"]);
    assert!(parse(&deck(q.clone()).to_string()).is_err());
    q["multiple"] = json!(true);
    assert!(parse(&deck(q).to_string()).is_ok());
    let mut q = horn();
    q["choices"] = json!([{"id": "a", "text": "x"}, {"id": "a", "text": "y"}]);
    assert!(parse(&deck(q).to_string()).is_err());
    let mut q = horn();
    q["choices"] = json!((0..7)
        .map(|i| json!({"id": format!("c{i}"), "text": "x"}))
        .collect::<Vec<_>>());
    q["correct"] = json!(["c0"]);
    assert!(parse(&deck(q).to_string()).is_err());
}

#[test]
fn unfinished_questions_block_publishing() {
    let q = json!({"type": "question", "id": "q1"});
    let found = codes(deck(q));
    assert!(found.contains(&(Severity::Blocker, "question_prompt_missing")));
    assert!(found.contains(&(Severity::Blocker, "question_choices")));
    assert!(found.contains(&(Severity::Blocker, "question_unanswered")));

    let mut q = horn();
    q["choices"][1]["text"] = json!(" ");
    assert!(codes(deck(q)).contains(&(Severity::Blocker, "question_choice_empty")));

    let mut q = horn();
    q["multiple"] = json!(true);
    q["correct"] = json!(["a", "b"]);
    assert_eq!(
        codes(deck(q)),
        vec![(Severity::Warning, "question_all_right")]
    );
}

#[test]
fn questions_are_spell_checked() {
    let mut q = horn();
    q["prompt"] = json!("What do you chekc first?");
    assert!(codes(deck(q)).contains(&(Severity::Warning, "spelling")));
}

#[test]
fn learners_never_get_answers_notes_or_hidden_slides() {
    let raw = deck(horn()).to_string();
    let out = learner_json(&raw).unwrap();
    assert!(!out.contains("correct"));
    assert!(!out.contains("explain"));
    assert!(!out.contains("near miss"));
    assert!(!out.contains("Hidden?"));
    assert!(out.contains("The horn"));
    assert!(out.contains("\"xp\":20"));
    // The learner copy is still a valid deck.
    assert!(parse(&out).is_ok());
    let d = parse(&raw).unwrap();
    assert_eq!(learner_deck(&d).slides.len(), 1);
}

#[test]
fn grading() {
    let d = parse(&deck(horn()).to_string()).unwrap();
    let right = grade(&d, "q1", &ids(&["a"])).unwrap();
    assert!(right.correct);
    assert_eq!(right.xp, 20);
    assert_eq!(right.correct_choice_ids, ids(&["a"]));
    assert_eq!(right.explain, "The horn warns people you are coming.");
    assert!(!grade(&d, "q1", &ids(&["b"])).unwrap().correct);

    // Not answers a learner could give.
    assert!(grade(&d, "q1", &[]).is_err());
    assert!(grade(&d, "q1", &ids(&["z"])).is_err());
    assert!(grade(&d, "q1", &ids(&["a", "b"])).is_err());
    assert!(grade(&d, "q1", &ids(&["a", "a"])).is_err());
    // Not a question, or on a hidden slide.
    assert!(grade(&d, "s1", &ids(&["a"])).is_err());
    assert!(grade(&d, "hq", &ids(&["a"])).is_err());
}

#[test]
fn choose_all_that_apply_needs_exactly_the_right_set() {
    let mut q = horn();
    q["multiple"] = json!(true);
    q["choices"] = json!([{"id": "a", "text": "Horn"}, {"id": "b", "text": "Brakes"}, {"id": "c", "text": "Radio"}]);
    q["correct"] = json!(["a", "b"]);
    let d = parse(&deck(q).to_string()).unwrap();
    assert!(grade(&d, "q1", &ids(&["b", "a"])).unwrap().correct);
    assert!(!grade(&d, "q1", &ids(&["a"])).unwrap().correct);
    assert!(!grade(&d, "q1", &ids(&["a", "b", "c"])).unwrap().correct);
}

#[test]
fn grade_json_round_trip() {
    let raw = deck(horn()).to_string();
    let out = grade_json(&raw, "q1", "[\"a\"]").unwrap();
    assert!(out.contains("\"correct\":true"));
    assert!(out.contains("\"correctChoiceIds\":[\"a\"]"));
    assert!(grade_json(&raw, "q1", "\"a\"").is_err());
}
