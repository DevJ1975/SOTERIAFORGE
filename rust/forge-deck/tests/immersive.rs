//! Forge Immersive lessons (deck format 2): parsing, kits, learner copies, grading,
//! the edit operations and the beat plan.

use std::collections::BTreeMap;

use forge_deck::immersive::{
    apply_ops, check_against_kits, grade_hunt, grade_inspect, grade_sequence, learner_lesson,
    normalize_lesson_json, parse_kit, parse_lesson, plan, touched, upgrade, Element, Interaction,
    Op, SceneKit, Stage, Tap, IMMERSIVE_FORMAT,
};

type Edit = Box<dyn FnOnce(&mut serde_json::Value)>;

const KIT: &str = include_str!("fixtures/immersive/forklift-bay.kit.json");
const LESSON: &str = include_str!("fixtures/immersive/forklift-preop.lesson.json");

fn kits() -> BTreeMap<String, SceneKit> {
    let kit = parse_kit(KIT).expect("kit parses");
    BTreeMap::from([(format!("kit:{}", kit.slug), kit)])
}

fn lesson_with(edit: impl FnOnce(&mut serde_json::Value)) -> Result<(), String> {
    let mut v: serde_json::Value = serde_json::from_str(LESSON).unwrap();
    edit(&mut v);
    parse_lesson(&v.to_string())
        .map(|_| ())
        .map_err(|e| e.to_string())
}

#[test]
fn sample_lesson_parses_and_resolves_against_its_kit() {
    let lesson = parse_lesson(LESSON).expect("lesson parses");
    assert_eq!(lesson.scenes.len(), 6);
    assert_eq!(check_against_kits(&lesson, &kits()), Vec::<String>::new());
    assert_eq!(
        lesson.kit_refs().into_iter().collect::<Vec<_>>(),
        vec!["kit:forklift-bay"]
    );
}

#[test]
fn canonical_json_round_trips() {
    let once = normalize_lesson_json(LESSON).unwrap();
    let twice = normalize_lesson_json(&once).unwrap();
    assert_eq!(once, twice);
    assert!(once.starts_with(&format!("{{\"format\":{IMMERSIVE_FORMAT}")));
}

#[test]
fn format_1_decks_upgrade_to_flat_scenes() {
    let v1 = r##"{"format":1,"slides":[
        {"id":"s1","title":"Hello","layout":"title","narration":{"script":"Hi"},
         "background":{"kind":"color","color":"#112233"},"blocks":[{"type":"text","id":"t1","text":"x"}]},
        {"id":"s2","hidden":true,"blocks":[]}]}"##;
    let lesson = parse_lesson(v1).unwrap();
    assert_eq!(lesson.scenes.len(), 2);
    let s1 = &lesson.scenes[0];
    assert!(matches!(
        s1.stage,
        Stage::Flat {
            background: Some(_)
        }
    ));
    assert_eq!(s1.beats.len(), 1);
    assert_eq!(s1.beats[0].id, "s1-b1");
    assert_eq!(s1.beats[0].narration.as_ref().unwrap().script, "Hi");
    assert!(lesson.scenes[1].hidden);
    // The upgrade itself is a valid format 2 lesson.
    let json = serde_json::to_string(&lesson).unwrap();
    assert_eq!(parse_lesson(&json).unwrap(), lesson);
    assert_eq!(upgrade(&forge_deck::parse(v1).unwrap()), lesson);
}

#[test]
fn rejects_broken_lessons_with_a_reason() {
    let cases: Vec<(&str, Edit)> = vec![
        (
            "isn't an element",
            Box::new(|v| v["scenes"][1]["beats"][1]["show"][0] = "nope".into()),
        ),
        (
            "used twice",
            Box::new(|v| v["scenes"][2]["id"] = "preop".into()),
        ),
        (
            "can't hold elements",
            Box::new(|v| {
                v["scenes"][0]["elements"] =
                    serde_json::json!([{"type":"label","id":"x","anchor":"forks","text":"x"}]);
            }),
        ),
        (
            "scene kit",
            Box::new(|v| v["scenes"][1]["stage"]["kitRef"] = "forklift-bay".into()),
        ),
        (
            "which isn't a scene",
            Box::new(|v| v["scenes"][1]["next"][0]["goto"] = "nowhere".into()),
        ),
        (
            "can't happen",
            Box::new(|v| v["scenes"][4]["next"][0]["when"]["result"] = "maybe".into()),
        ),
        (
            "earlier beat",
            Box::new(|v| v["scenes"][1]["beats"][4]["reveal"] = "preop-b1".into()),
        ),
        (
            "both a target and a decoy",
            Box::new(|v| {
                v["scenes"][1]["beats"][3]["interaction"]["decoys"] = serde_json::json!(["leak"]);
            }),
        ),
        (
            "hotspots only",
            Box::new(|v| {
                v["scenes"][1]["beats"][2]["interaction"]["hotspots"] = serde_json::json!(["leak"]);
            }),
        ),
        (
            "time limit",
            Box::new(|v| v["scenes"][1]["beats"][3]["interaction"]["timeLimitS"] = 0.into()),
        ),
        (
            "shape is wrong",
            Box::new(|v| v["scenes"][1]["beats"][0]["sparkles"] = true.into()),
        ),
        (
            "at least one beat",
            Box::new(|v| v["scenes"][0]["beats"] = serde_json::json!([])),
        ),
        ("not supported", Box::new(|v| v["format"] = 3.into())),
    ];
    for (want, edit) in cases {
        let err = lesson_with(edit).expect_err(want);
        assert!(err.contains(want), "expected {want:?} in {err:?}");
    }
}

#[test]
fn kit_problems_are_listed() {
    let mut v: serde_json::Value = serde_json::from_str(LESSON).unwrap();
    v["scenes"][1]["elements"][0]["anchor"] = "roof".into();
    v["scenes"][1]["beats"][1]["camera"] = "drone".into();
    let lesson = parse_lesson(&v.to_string()).unwrap();
    let problems = check_against_kits(&lesson, &kits());
    assert_eq!(problems.len(), 2, "{problems:?}");
    assert!(problems[0].contains("anchor \"roof\""));
    assert!(problems[1].contains("camera \"drone\""));
    assert_eq!(check_against_kits(&lesson, &BTreeMap::new()).len(), 4); // 4 kit scenes, no kits
}

#[test]
fn kits_validate() {
    assert!(parse_kit(KIT).is_ok());
    let mut v: serde_json::Value = serde_json::from_str(KIT).unwrap();
    v["anchors"][0]["region"]["x"] = 900.into();
    assert!(parse_kit(&v.to_string())
        .unwrap_err()
        .to_string()
        .contains("outside"));
    let mut v: serde_json::Value = serde_json::from_str(KIT).unwrap();
    v["layers"] = serde_json::json!([v["layers"][0]]);
    assert!(parse_kit(&v.to_string())
        .unwrap_err()
        .to_string()
        .contains("2 to 8 layers"));
    let kit = parse_kit(KIT).unwrap();
    assert_eq!(kit.camera("wide").unwrap().zoom, 1000, "wide always exists");
}

#[test]
fn learners_never_get_answer_keys() {
    let lesson = parse_lesson(LESSON).unwrap();
    let learner = learner_lesson(&lesson);
    let json = serde_json::to_string(&learner).unwrap();
    let preop = learner.scene("preop").unwrap();
    // Hunt targets, and the elements they point at, stay on the server.
    for secret in ["leak", "pallet", "pedestrian"] {
        assert!(preop.element(secret).is_none(), "{secret} leaked");
    }
    match &preop.beat("preop-b4").unwrap().interaction {
        Some(Interaction::Hunt { targets, .. }) => assert!(targets.is_empty()),
        other => panic!("{other:?}"),
    }
    // Hotspots stay: they are not answers.
    assert!(preop.element("hs-forks").is_some());
    // Question answers, explanations and presenter notes are gone.
    assert!(!json.contains("\"correct\""));
    assert!(!json.contains("cracked fork can snap"));
    assert!(!json.contains("Pause after the hunt"));
    // Sequence steps are shuffled, deterministically, never in the right order.
    let steps =
        |l: &forge_deck::immersive::Lesson| match &l.scene("order").unwrap().beats[0].interaction {
            Some(Interaction::Sequence { steps, .. }) => {
                steps.iter().map(|s| s.id.clone()).collect::<Vec<_>>()
            }
            _ => unreachable!(),
        };
    assert_ne!(steps(&learner), steps(&lesson));
    assert_eq!(steps(&learner), steps(&learner_lesson(&lesson)));
    // A learner copy is still a valid lesson the apps can parse.
    parse_lesson(&json).expect("learner copy parses");
}

#[test]
fn hunts_grade_taps_against_anchor_regions() {
    let lesson = parse_lesson(LESSON).unwrap();
    let kit = parse_kit(KIT).unwrap();
    let centre = |name: &str| {
        let (x, y) = kit.anchor(name).unwrap().region.center();
        Tap { x, y }
    };
    let all = [
        centre("floor-left"),
        centre("pallet-stack"),
        centre("aisle"),
    ];
    let g = grade_hunt(&lesson, &kit, "preop-b4", &all).unwrap();
    assert!(g.passed);
    assert_eq!(g.found, ["leak", "pallet", "pedestrian"]);
    assert_eq!(g.xp, 20);

    let g = grade_hunt(&lesson, &kit, "preop-b4", &all[..2]).unwrap();
    assert!(!g.passed);
    assert_eq!(g.missed, ["pedestrian"]);
    assert_eq!(g.xp, 13); // 20 * 2/3, rounded down

    // A tap just outside the region still counts (fingers are not pixels)...
    let r = kit.anchor("aisle").unwrap().region;
    let near = Tap {
        x: r.x + r.w + 20,
        y: r.y + 10,
    };
    assert_eq!(
        grade_hunt(&lesson, &kit, "preop-b4", &[near])
            .unwrap()
            .found,
        ["pedestrian"]
    );
    // ...far outside doesn't, and mashing the screen fails the hunt.
    let mut mash = all.to_vec();
    mash.extend(std::iter::repeat_n(Tap { x: 990, y: 10 }, 4));
    let g = grade_hunt(&lesson, &kit, "preop-b4", &mash).unwrap();
    assert!(!g.passed);
    assert_eq!(g.wrong_taps, 4);

    assert!(
        grade_hunt(&lesson, &kit, "preop-b3", &all).is_err(),
        "not a hunt"
    );
    assert!(grade_hunt(&lesson, &kit, "preop-b4", &[Tap { x: 1001, y: 0 }]).is_err());
}

#[test]
fn sequences_and_inspections_grade() {
    let lesson = parse_lesson(LESSON).unwrap();
    let right: Vec<String> = ["st-walk", "st-seat", "st-horn", "st-brakes", "st-record"]
        .map(String::from)
        .to_vec();
    let g = grade_sequence(&lesson, "order-b1", &right).unwrap();
    assert!(g.passed && g.xp == 15 && g.in_place == 5);
    let mut swapped = right.clone();
    swapped.swap(1, 2);
    let g = grade_sequence(&lesson, "order-b1", &swapped).unwrap();
    assert!(!g.passed && g.xp == 0 && g.in_place == 3);
    assert!(grade_sequence(&lesson, "order-b1", &right[..4]).is_err());

    let opened = ["hs-forks", "hs-mast", "hs-tires"].map(String::from);
    assert!(grade_inspect(&lesson, "preop-b3", &opened).unwrap().passed);
    assert!(
        !grade_inspect(&lesson, "preop-b3", &opened[..2])
            .unwrap()
            .passed
    );
}

#[test]
fn beat_plans_accumulate_shows_and_cameras() {
    let lesson = parse_lesson(LESSON).unwrap();
    let ids = |p: &forge_deck::immersive::BeatPlan| {
        p.visible
            .iter()
            .map(|e| e.id().to_string())
            .collect::<Vec<_>>()
    };

    let p0 = plan(&lesson, "preop", 0).unwrap();
    assert_eq!(p0.camera.as_deref(), Some("wide"));
    assert!(p0.visible.is_empty());
    assert!(p0.transition.is_some());

    let p1 = plan(&lesson, "preop", 1).unwrap();
    assert_eq!(p1.camera.as_deref(), Some("forks"));
    assert_eq!(ids(&p1), ["hs-forks"]);
    assert_eq!(p1.emphasized, ["hs-forks"]);
    assert!(p1.transition.is_none());

    let p2 = plan(&lesson, "preop", 2).unwrap();
    assert_eq!(ids(&p2), ["hs-forks", "hs-mast", "hs-tires", "plate"]);
    assert_eq!(
        p2.list_fallback[0],
        "Forks: Look for cracks at the heel and bent tips."
    );

    let p3 = plan(&lesson, "preop", 3).unwrap();
    assert!(
        p3.visible.is_empty(),
        "beat 4 hides the hotspots for the hunt"
    );
    assert!(matches!(p3.interaction, Some(Interaction::Hunt { .. })));

    let p4 = plan(&lesson, "preop", 4).unwrap();
    assert_eq!(ids(&p4), ["leak", "pallet", "pedestrian"]);
    assert_eq!(p4.camera.as_deref(), Some("wide"), "camera carries over");

    // A learner's plan skips the hidden targets until the server reveals them.
    assert!(plan(&learner_lesson(&lesson), "preop", 4)
        .unwrap()
        .visible
        .is_empty());

    let flat = plan(&lesson, "intro", 0).unwrap();
    assert_eq!(flat.camera, None);
    assert!(plan(&lesson, "preop", 9).is_err());
    assert!(plan(&lesson, "nope", 0).is_err());
}

#[test]
fn ops_apply_all_or_nothing_and_report_changed_scenes() {
    let lesson = parse_lesson(LESSON).unwrap();
    let ops: Vec<Op> = serde_json::from_str(
        r#"[
        {"op":"add_element","scene":"preop","element":{"type":"label","id":"guard","anchor":"overhead-guard","text":"Overhead guard"}},
        {"op":"update_beat","beat":{"id":"preop-b2","camera":"forks","show":["hs-forks","guard"],"emphasis":"glow"}},
        {"op":"update_scene","id":"intro","title":"Pre-op walkaround: every shift"},
        {"op":"move_scene","id":"wrap","after":"intro"}
    ]"#,
    )
    .unwrap();
    let out = apply_ops(&lesson, &ops).unwrap();
    assert_eq!(out.changed_scene_ids, ["intro", "wrap", "preop"]);
    assert_eq!(out.lesson.scenes[1].id, "wrap");
    assert_eq!(
        out.lesson.scene("intro").unwrap().title,
        "Pre-op walkaround: every shift"
    );
    assert!(plan(&out.lesson, "preop", 1)
        .unwrap()
        .visible
        .iter()
        .any(|e| e.id() == "guard"));
    assert_eq!(
        touched(&ops).into_iter().collect::<Vec<_>>(),
        ["guard", "intro", "preop", "preop-b2", "wrap"]
    );

    // One bad op and nothing changes; the error names the op.
    let bad: Vec<Op> = serde_json::from_str(
        r#"[{"op":"update_scene","id":"intro","title":"New"},{"op":"remove_beat","id":"ghost"}]"#,
    )
    .unwrap();
    let err = apply_ops(&lesson, &bad).unwrap_err().to_string();
    assert!(err.starts_with("Edit 2:"), "{err}");

    // Ops that leave the lesson invalid are refused too.
    let dup: Vec<Op> = serde_json::from_str(
        r#"[{"op":"add_element","scene":"preop","element":{"type":"label","id":"leak","anchor":"forks","text":"x"}}]"#,
    )
    .unwrap();
    assert!(apply_ops(&lesson, &dup)
        .unwrap_err()
        .to_string()
        .contains("used twice"));
}

#[test]
fn removing_things_cleans_up_references() {
    let lesson = parse_lesson(LESSON).unwrap();
    // Removing a hunt target takes it out of the hunt and the reveal beat.
    let out = apply_ops(
        &lesson,
        &[Op::RemoveElement {
            id: "pallet".into(),
        }],
    )
    .unwrap();
    let preop = out.lesson.scene("preop").unwrap();
    match &preop.beat("preop-b4").unwrap().interaction {
        Some(Interaction::Hunt { targets, .. }) => assert_eq!(targets, &["leak", "pedestrian"]),
        _ => unreachable!(),
    }
    assert!(!preop
        .beat("preop-b5")
        .unwrap()
        .show
        .contains(&"pallet".to_string()));

    // Removing a scene drops branches into it.
    let out = apply_ops(
        &lesson,
        &[Op::RemoveScene {
            id: "near-miss".into(),
        }],
    )
    .unwrap();
    assert!(out.lesson.scene("preop").unwrap().next.is_empty());
    assert!(out.lesson.scene("decide").unwrap().next.is_empty());
    assert_eq!(out.changed_scene_ids, ["preop", "decide", "near-miss"]);

    // Removing the hunt beat drops its branch and the reveal pointing at it.
    let out = apply_ops(
        &lesson,
        &[Op::RemoveBeat {
            id: "preop-b4".into(),
        }],
    )
    .unwrap();
    let preop = out.lesson.scene("preop").unwrap();
    assert!(preop.next.is_empty());
    assert_eq!(preop.beat("preop-b5").unwrap().reveal, None);

    // Beats move within their scene.
    let out = apply_ops(
        &lesson,
        &[Op::MoveBeat {
            id: "preop-b2".into(),
            after: None,
        }],
    )
    .unwrap();
    assert_eq!(out.lesson.scene("preop").unwrap().beats[0].id, "preop-b2");
}

#[test]
fn element_text_feeds_the_list_form() {
    let e = Element::Hotspot {
        id: "x".into(),
        anchor: "forks".into(),
        label: "Forks".into(),
        detail: String::new(),
    };
    assert_eq!(e.text(), "Forks");
}

#[test]
fn any_answer_grades_through_one_entry_point() {
    use forge_deck::immersive::grade_answer_json;
    let kits = format!("[{KIT}]");
    let grade = |beat: &str, answer: &str| -> serde_json::Value {
        serde_json::from_str(&grade_answer_json(LESSON, &kits, beat, answer).unwrap()).unwrap()
    };
    let kit = parse_kit(KIT).unwrap();
    let (x, y) = kit.anchor("aisle").unwrap().region.center();
    let hunt = grade("preop-b4", &format!(r#"{{"taps":[{{"x":{x},"y":{y}}}]}}"#));
    assert_eq!(hunt["kind"], "hunt");
    assert_eq!(hunt["passed"], false);
    assert_eq!(hunt["found"], serde_json::json!(["pedestrian"]));

    let order = grade(
        "order-b1",
        r#"{"order":["st-walk","st-seat","st-horn","st-brakes","st-record"]}"#,
    );
    assert_eq!(
        (order["passed"].as_bool(), order["xp"].as_u64()),
        (Some(true), Some(15))
    );

    let inspect = grade("preop-b3", r#"{"opened":["hs-forks"]}"#);
    assert_eq!(inspect["passed"], false);

    let vote = grade("decide-b1", r#"{"optionId":"stop"}"#);
    assert_eq!(vote["kind"], "vote");
    assert!(vote["passed"].is_null());

    for (beat, answer) in [
        ("decide-b1", r#"{"optionId":"fly"}"#),
        ("preop-b4", r#"{"order":["x"]}"#),
        ("intro-b1", r#"{"optionId":"go"}"#),
        ("preop-b4", r#"{"taps":[],"extra":1}"#),
    ] {
        assert!(
            grade_answer_json(LESSON, &kits, beat, answer).is_err(),
            "{beat} {answer}"
        );
    }
    assert!(
        grade_answer_json(LESSON, "[]", "preop-b4", r#"{"taps":[]}"#).is_err(),
        "no kit"
    );
}

// --- Panoramas (phase 8) ---------------------------------------------------------------
const DOCK: &str = include_str!("fixtures/immersive/loading-dock-360.kit.json");

#[test]
fn the_360_dock_kit_is_valid_and_its_door_spans_north() {
    let kit = parse_kit(DOCK).expect("panorama kit parses");
    let door = kit.anchor("dock-door").expect("door anchor").region;
    // 940 + 120 runs past 1000: allowed only because a panorama wraps.
    assert!(door.x + door.w > 1000);
    // A tap just east of north (x 20) and one just west (x 960) both hit the door.
    assert!(door.contains(20, 400, 0, true));
    assert!(door.contains(960, 400, 0, true));
    assert!(!door.contains(20, 400, 0, false));
    // The same region on a flat kit is rejected.
    let flat = DOCK.replacen("\"panorama\"", "\"layered\"", 1).replacen(
        "\"layers\": [",
        "\"layers\": [{ \"id\": \"back\", \"assetRef\": \"asset:00000000-0000-4000-8000-000000000011\", \"depth\": 0 },",
        1,
    );
    assert!(parse_kit(&flat)
        .unwrap_err()
        .to_string()
        .contains("dock-door"));
}
