//! Format 3 golden runs: one per template, through the JSON entry points the game and
//! the server use. If one of these changes, logs recorded under the old rules no longer
//! replay the same way: bump RULES_VERSION.

use forge_sim::{plan_json, replay_json, validate_scenario_json};
use serde_json::{json, Value};

fn run(game: &Value, seed: u64, log: &[(u64, &str)]) -> Value {
    let actions: Vec<Value> = log
        .iter()
        .map(|(t, s)| json!({"t": t, "step": s}))
        .collect();
    let out = replay_json(
        &game.to_string(),
        &seed.to_string(),
        &json!(actions).to_string(),
    )
    .expect("replays");
    serde_json::from_str(&out).unwrap()
}

fn run_err(game: &Value, log: &[(u64, &str)]) -> String {
    let actions: Vec<Value> = log
        .iter()
        .map(|(t, s)| json!({"t": t, "step": s}))
        .collect();
    replay_json(&game.to_string(), "1", &json!(actions).to_string())
        .unwrap_err()
        .to_string()
}

fn plan(game: &Value, seed: u64) -> Value {
    serde_json::from_str(&plan_json(&game.to_string(), &seed.to_string()).unwrap()).unwrap()
}

fn verdicts(out: &Value) -> Vec<(String, String)> {
    out["game"]["items"]
        .as_array()
        .unwrap()
        .iter()
        .map(|i| {
            (
                i["id"].as_str().unwrap().into(),
                i["verdict"].as_str().unwrap().into(),
            )
        })
        .collect()
}

// ------------------------------------------------------------- Hazard Hunt (L3 exit route)

fn hunt() -> Value {
    json!({
        "id": "l03.hunt", "format": 3, "passScore": 80, "parTimeMs": 60000, "minDurationMs": 5000,
        "game": {
            "template": "hazard_hunt",
            "reasons": ["narrows-route", "locked-exit", "unlit-sign", "blocks-extinguisher"],
            "tags": 4,
            "spots": [
                {"id": "pull"},
                {"id": "pallets", "reason": "narrows-route"},
                {"id": "chain", "reason": "locked-exit", "critical": true},
                {"id": "sign", "reason": "unlit-sign"},
                {"id": "ext"},
                {"id": "floor"}
            ]
        }
    })
}

#[test]
fn hunt_clean_run_scores_100_with_full_bonus() {
    let out = run(
        &hunt(),
        9,
        &[
            (10_000, "tag:pallets:narrows-route"),
            (20_000, "tag:chain:locked-exit"),
            (30_000, "tag:sign:unlit-sign"),
        ],
    );
    assert_eq!(out["score"], 100);
    assert_eq!(out["passed"], true);
    assert_eq!(out["game"]["timeBonus"], 15);
    assert_eq!(out["game"]["arcadePoints"], 1150);
    assert_eq!(out["rulesVersion"], 3);
}

#[test]
fn hunt_wrong_reason_is_half_credit_and_a_decoy_costs_a_point() {
    let out = run(
        &hunt(),
        9,
        &[
            (10_000, "tag:pallets:unlit-sign"),
            (20_000, "tag:chain:locked-exit"),
            (30_000, "tag:sign:unlit-sign"),
            (40_000, "tag:floor:narrows-route"),
        ],
    );
    // 1 + 2 + 2 = 5 of 6, less 1 decoy = 4/6 = 67.
    assert_eq!(out["score"], 67);
    assert_eq!(out["passed"], false);
    assert_eq!(out["game"]["timeBonus"], 0);
    let v = verdicts(&out);
    assert!(v.contains(&("pallets".into(), "partial".into())));
    assert!(v.contains(&("floor".into(), "wrong".into())));
}

#[test]
fn hunt_missing_a_critical_hazard_fails_even_with_a_good_score() {
    let mut game = hunt();
    game["passScore"] = json!(60);
    let out = run(
        &game,
        9,
        &[
            (10_000, "tag:pallets:narrows-route"),
            (20_000, "tag:sign:unlit-sign"),
        ],
    );
    assert_eq!(out["score"], 67);
    assert_eq!(out["critical"], "chain");
    assert_eq!(out["passed"], false);
}

#[test]
fn hunt_rejects_impossible_logs() {
    let g = hunt();
    assert!(run_err(
        &g,
        &[
            (1, "tag:pallets:narrows-route"),
            (2, "tag:pallets:narrows-route")
        ]
    )
    .contains("already tagged"));
    assert!(run_err(&g, &[(1, "tag:nope:narrows-route")]).contains("no spot"));
    assert!(run_err(&g, &[(1, "sort:pallets:x")]).contains("no \"sort\""));
    let five = [
        (1, "tag:pull:narrows-route"),
        (2, "tag:pallets:narrows-route"),
        (3, "tag:chain:locked-exit"),
        (4, "tag:sign:unlit-sign"),
        (5, "tag:ext:unlit-sign"),
    ];
    assert!(run_err(&g, &five).contains("out of tags"));
}

#[test]
fn a_run_faster_than_possible_fails() {
    let out = run(
        &hunt(),
        9,
        &[
            (100, "tag:pallets:narrows-route"),
            (200, "tag:chain:locked-exit"),
            (300, "tag:sign:unlit-sign"),
        ],
    );
    assert_eq!(out["score"], 100);
    assert_eq!(out["tooFast"], true);
    assert_eq!(out["passed"], false);
}

#[test]
fn time_bonus_falls_off_between_par_and_twice_par() {
    let three = |t: u64| {
        run(
            &hunt(),
            9,
            &[
                (1000, "tag:pallets:narrows-route"),
                (2000, "tag:chain:locked-exit"),
                (t, "tag:sign:unlit-sign"),
            ],
        )
    };
    assert_eq!(three(60_000)["game"]["timeBonus"], 15);
    assert_eq!(three(90_000)["game"]["timeBonus"], 7);
    assert_eq!(three(120_000)["game"]["timeBonus"], 0);
}

// ------------------------------------------------------------- Conveyor Sort (L3 fight or get out)

fn conveyor() -> Value {
    json!({
        "id": "l03.fight", "format": 3, "passScore": 75,
        "game": {
            "template": "conveyor_sort", "waves": 3, "holdSlots": 1,
            "bins": ["fight", "out"],
            "items": [
                {"id": "small", "to": "fight"},
                {"id": "wall", "to": "out", "critical": true},
                {"id": "smoke", "to": "out"},
                {"id": "unknown", "to": "out"},
                {"id": "blocked", "to": "out", "critical": true},
                {"id": "rag", "to": "fight"},
                {"id": "water", "to": "out"}
            ]
        }
    })
}

fn answer_for(id: &str) -> &'static str {
    if id == "small" || id == "rag" {
        "fight"
    } else {
        "out"
    }
}

#[test]
fn conveyor_plan_is_seeded_and_deals_waves_that_grow() {
    let a = plan(&conveyor(), 42);
    assert_eq!(a, plan(&conveyor(), 42));
    assert_ne!(a["order"], plan(&conveyor(), 43)["order"]);
    let sizes: Vec<usize> = a["waves"]
        .as_array()
        .unwrap()
        .iter()
        .map(|w| w.as_array().unwrap().len())
        .collect();
    assert_eq!(sizes, vec![2, 2, 3]);
}

#[test]
fn conveyor_clean_run_in_wave_order() {
    let p = plan(&conveyor(), 42);
    let steps: Vec<String> = p["order"]
        .as_array()
        .unwrap()
        .iter()
        .map(|v| {
            let id = v.as_str().unwrap();
            format!("sort:{id}:{}", answer_for(id))
        })
        .collect();
    let log: Vec<(u64, &str)> = steps
        .iter()
        .enumerate()
        .map(|(i, s)| (i as u64 * 1000, s.as_str()))
        .collect();
    let out = run(&conveyor(), 42, &log);
    assert_eq!(out["score"], 100);
    assert_eq!(out["passed"], true);
}

#[test]
fn conveyor_hold_bay_lets_an_item_wait_past_its_wave() {
    let p = plan(&conveyor(), 42);
    let order: Vec<&str> = p["order"]
        .as_array()
        .unwrap()
        .iter()
        .map(|v| v.as_str().unwrap())
        .collect();
    let first = order[0];
    let mut steps = vec![format!("hold:{first}")];
    for id in &order[1..] {
        steps.push(format!("sort:{id}:{}", answer_for(id)));
    }
    steps.push(format!("sort:{first}:{}", answer_for(first)));
    let log: Vec<(u64, &str)> = steps
        .iter()
        .enumerate()
        .map(|(i, s)| (i as u64, s.as_str()))
        .collect();
    assert_eq!(run(&conveyor(), 42, &log)["score"], 100);
}

#[test]
fn conveyor_wrong_bin_on_a_critical_item_fails_the_run() {
    let p = plan(&conveyor(), 42);
    let steps: Vec<String> = p["order"]
        .as_array()
        .unwrap()
        .iter()
        .map(|v| {
            let id = v.as_str().unwrap();
            let bin = if id == "wall" {
                "fight"
            } else {
                answer_for(id)
            };
            format!("sort:{id}:{bin}")
        })
        .collect();
    let log: Vec<(u64, &str)> = steps
        .iter()
        .enumerate()
        .map(|(i, s)| (i as u64, s.as_str()))
        .collect();
    let out = run(&conveyor(), 42, &log);
    assert_eq!(out["score"], 86); // 6 of 7
    assert_eq!(out["critical"], "wall");
    assert_eq!(out["passed"], false);
}

#[test]
fn conveyor_items_left_on_the_belt_are_missed() {
    let out = run(&conveyor(), 42, &[]);
    assert_eq!(out["score"], 0);
    assert_eq!(out["missedRequired"], json!(["wall", "blocked"]));
}

#[test]
fn conveyor_rejects_jumping_ahead_a_wave() {
    let p = plan(&conveyor(), 42);
    let last = p["waves"][2][0].as_str().unwrap().to_string();
    let step = format!("sort:{last}:out");
    assert!(run_err(&conveyor(), &[(1, &step)]).contains("still on the belt"));
}

// ------------------------------------------------------------- Switchboard (L3 fire classes)

fn board() -> Value {
    json!({
        "id": "l03.classes", "format": 3, "passScore": 80,
        "game": {
            "template": "switchboard",
            "sockets": ["A", "B", "C", "D", "K"],
            "calls": [
                {"id": "cardboard", "to": "A"},
                {"id": "solvent", "to": "B"},
                {"id": "motor", "to": "C", "critical": true},
                {"id": "magnesium", "to": "D"},
                {"id": "fryer", "to": "K"},
                {"id": "pallets", "to": "A"}
            ]
        }
    })
}

#[test]
fn switchboard_reuses_sockets_and_scores_each_call_once() {
    let out = run(
        &board(),
        5,
        &[
            (1, "patch:cardboard:A"),
            (2, "patch:solvent:B"),
            (3, "patch:motor:C"),
            (4, "patch:magnesium:D"),
            (5, "drop:fryer"),
            (6, "patch:pallets:A"),
        ],
    );
    assert_eq!(out["score"], 83); // 5 of 6
    assert_eq!(out["passed"], true);
    assert!(verdicts(&out).contains(&("fryer".into(), "missed".into())));
    assert!(
        run_err(&board(), &[(1, "patch:motor:C"), (2, "patch:motor:B")])
            .contains("already answered")
    );
}

#[test]
fn switchboard_water_on_a_live_motor_fails() {
    let out = run(&board(), 5, &[(1, "patch:motor:A")]);
    assert_eq!(out["critical"], "motor");
}

// ------------------------------------------------------------- Shift Call

fn shift() -> Value {
    json!({
        "id": "l03.apply", "format": 3, "passScore": 100,
        "game": {
            "template": "shift_call",
            "beats": [
                {"id": "drill", "choices": ["keep", "evacuate", "check"], "correct": "evacuate", "critical": true, "stopWindow": [2000, 6000]},
                {"id": "phone", "choices": ["run-in", "stay", "ask"], "correct": "stay"}
            ]
        }
    })
}

#[test]
fn shift_call_hats_follow_the_wager_and_a_sharp_stop() {
    let out = run(
        &shift(),
        3,
        &[
            (0, "start:drill"),
            (3000, "stop:drill"),
            (4000, "answer:drill:evacuate:3"),
            (5000, "start:phone"),
            (9000, "answer:phone:stay:2"),
        ],
    );
    assert_eq!(out["score"], 100);
    assert_eq!(out["passed"], true);
    assert_eq!(out["game"]["hats"], 6); // 3 + 2 + 1 sharp STOP
}

#[test]
fn shift_call_a_wrong_bet_loses_hats_and_a_wrong_critical_call_fails() {
    let out = run(
        &shift(),
        3,
        &[
            (0, "start:drill"),
            (9000, "stop:drill"),
            (9500, "answer:drill:keep:3"),
            (10_000, "start:phone"),
            (12_000, "answer:phone:stay:1"),
        ],
    );
    assert_eq!(out["score"], 50);
    assert_eq!(out["game"]["hats"], -2);
    assert_eq!(out["critical"], "drill");
    assert_eq!(out["game"]["arcadePoints"], 490);
}

#[test]
fn shift_call_rejects_bad_wagers_and_answers_before_start() {
    assert!(run_err(
        &shift(),
        &[(0, "start:drill"), (1, "answer:drill:evacuate:4")]
    )
    .contains("wager"));
    assert!(run_err(&shift(), &[(0, "answer:drill:evacuate:1")]).contains("isn't waiting"));
}

// ------------------------------------------------------------- Shift Call, ordered (role-play)

/// A three-call story: the edge call branches. Step back and the foreman asks you to
/// report it; go up anyway and a near-miss beat follows. The ladder call plays either way.
fn story() -> Value {
    json!({
        "id": "fw.story", "format": 3, "passScore": 80,
        "game": {
            "template": "shift_call",
            "ordered": true,
            "beats": [
                {"id": "edge", "choices": ["step-back", "go-up"], "correct": "step-back", "critical": true},
                {"id": "report", "choices": ["tell-foreman", "say-nothing"], "correct": "tell-foreman",
                 "after": {"beat": "edge", "choice": "step-back"}},
                {"id": "near-miss", "choices": ["stop-report", "keep-going"], "correct": "stop-report",
                 "after": {"beat": "edge", "choice": "go-up"}},
                {"id": "ladder", "choices": ["reset", "climb"], "correct": "reset", "after": {"beat": "edge"}}
            ]
        }
    })
}

fn skipped(out: &Value) -> Vec<String> {
    out["game"]["skipped"]
        .as_array()
        .map(|a| a.iter().map(|x| x.as_str().unwrap().to_string()).collect())
        .unwrap_or_default()
}

#[test]
fn ordered_shift_call_plays_in_story_order_whatever_the_seed() {
    for seed in [1, 2, 3, 99] {
        assert_eq!(
            plan(&story(), seed)["order"],
            json!(["edge", "report", "near-miss", "ladder"])
        );
    }
    // A beat listed before the one it waits on plays straight after it, then the file
    // order carries on.
    let mut g = story();
    let beats = g["game"]["beats"].as_array_mut().unwrap();
    let ladder = beats.pop().unwrap();
    beats.insert(0, ladder);
    assert_eq!(
        plan(&g, 1)["order"],
        json!(["edge", "ladder", "report", "near-miss"])
    );
}

#[test]
fn ordered_shift_call_scores_only_the_path_taken() {
    let out = run(
        &story(),
        1,
        &[
            (0, "start:edge"),
            (1000, "answer:edge:step-back:1"),
            (2000, "start:report"),
            (3000, "answer:report:tell-foreman:1"),
            (4000, "start:ladder"),
            (5000, "answer:ladder:reset:1"),
        ],
    );
    assert_eq!(out["score"], 100);
    assert_eq!(out["passed"], true);
    assert_eq!(out["totalPoints"], 3);
    assert_eq!(skipped(&out), vec!["near-miss"]);
    assert_eq!(
        verdicts(&out),
        vec![
            ("edge".into(), "correct".into()),
            ("report".into(), "correct".into()),
            ("ladder".into(), "correct".into())
        ]
    );
}

#[test]
fn ordered_shift_call_a_wrong_critical_call_plays_its_branch_then_fails() {
    let out = run(
        &story(),
        1,
        &[
            (0, "start:edge"),
            (1000, "answer:edge:go-up:1"),
            (2000, "start:near-miss"),
            (3000, "answer:near-miss:stop-report:1"),
            (4000, "start:ladder"),
            (5000, "answer:ladder:reset:1"),
        ],
    );
    // 2 of 3 is 67, and the critical miss fails it on its own anyway.
    assert_eq!(out["score"], 67);
    assert_eq!(out["passed"], false);
    assert_eq!(out["critical"], "edge");
    assert_eq!(skipped(&out), vec!["report"]);
}

#[test]
fn ordered_shift_call_rejects_beats_off_the_path_or_out_of_turn() {
    // The gate beat hasn't been answered yet.
    assert!(run_err(&story(), &[(0, "start:report")]).contains("isn't open yet"));
    // The learner stepped back, so the near-miss beat isn't on this path.
    assert!(run_err(
        &story(),
        &[
            (0, "start:edge"),
            (1, "answer:edge:step-back:1"),
            (2, "start:near-miss")
        ]
    )
    .contains("isn't on this path"));
    // The report beat is live and unanswered, so the ladder can't jump ahead of it.
    assert!(run_err(
        &story(),
        &[
            (0, "start:edge"),
            (1, "answer:edge:step-back:1"),
            (2, "start:ladder")
        ]
    )
    .contains("\"report\" comes first"));
}

#[test]
fn ordered_shift_call_an_unplayed_live_beat_is_missed_and_its_children_skipped() {
    // The run ends straight after the edge call: report is live and missed, the ladder
    // (which only needs the edge answered) is live and missed too.
    let out = run(
        &story(),
        1,
        &[(0, "start:edge"), (1000, "answer:edge:step-back:1")],
    );
    assert_eq!(out["totalPoints"], 3);
    assert_eq!(skipped(&out), vec!["near-miss"]);
    // Nothing answered at all: the gated beats can't be live, so only the first counts.
    let out = run(&story(), 1, &[]);
    assert_eq!(out["totalPoints"], 1);
    assert_eq!(out["missedRequired"], json!(["edge"]));
}

#[test]
fn ordered_shift_call_validation_names_the_bad_gate() {
    let bad = |edit: &dyn Fn(&mut Value)| {
        let mut g = story();
        edit(&mut g);
        validate_scenario_json(&g.to_string())
            .unwrap_err()
            .to_string()
    };
    assert!(
        bad(&|g| g["game"]["beats"][1]["after"]["beat"] = json!("nope")).contains("unknown beat")
    );
    assert!(
        bad(&|g| g["game"]["beats"][1]["after"]["choice"] = json!("jump"))
            .contains("doesn't offer")
    );
    assert!(bad(&|g| g["game"]["beats"][0]["after"] = json!({"beat": "ladder"})).contains("cycle"));
    assert!(bad(&|g| g["game"]["beats"][0]["after"] = json!({"beat": "edge"})).contains("cycle"));
    assert!(bad(&|g| g["game"]["ordered"] = json!(false)).contains("isn't `ordered`"));
    assert!(bad(&|g| g["game"]["beats"][1]["after"]["extra"] = json!(1)).contains("unknown field"));
}

#[test]
fn flat_shift_call_is_unchanged_by_the_role_play_rules() {
    // No `ordered`: still shuffled by the seed, no skipped list in the result, and
    // `ordered: false` written out reads the same as leaving it off.
    let a = plan(&shift(), 3);
    let mut explicit = shift();
    explicit["game"]["ordered"] = json!(false);
    assert_eq!(plan(&explicit, 3), a);
    let out = run(
        &shift(),
        3,
        &[(0, "start:phone"), (10, "answer:phone:stay:1")],
    );
    assert!(out["game"].get("skipped").is_none());
    assert_eq!(out["totalPoints"], 2);
}

// ------------------------------------------------------------- Procedure Bench (L7 lockout)

fn bench() -> Value {
    json!({
        "id": "l07.bench", "format": 3, "passScore": 80,
        "game": {
            "template": "procedure_bench", "criticalCap": 60,
            "steps": [
                {"id": "prepare"},
                {"id": "notify", "after": ["prepare"]},
                {"id": "shutdown", "after": ["notify"]},
                {"id": "isolate", "after": ["shutdown"], "critical": true},
                {"id": "lock", "after": ["isolate"], "critical": true},
                {"id": "release", "after": ["lock"], "critical": true},
                {"id": "verify", "after": ["release"], "critical": true}
            ],
            "inherited": [
                {"id": "no-bleed", "done": ["prepare", "notify", "shutdown", "isolate", "lock"], "wrong": "release"}
            ]
        }
    })
}

const FRESH: [&str; 7] = [
    "do:prepare",
    "do:notify",
    "do:shutdown",
    "do:isolate",
    "do:lock",
    "do:release",
    "do:verify",
];

fn seed_for(inherited: bool) -> u64 {
    (0..100)
        .find(|s| plan(&bench(), *s)["inherited"].is_null() != inherited)
        .unwrap()
}

#[test]
fn bench_fresh_job_in_order_scores_100() {
    let log: Vec<(u64, &str)> = FRESH
        .iter()
        .enumerate()
        .map(|(i, s)| (i as u64, *s))
        .collect();
    let out = run(&bench(), seed_for(false), &log);
    assert_eq!(out["score"], 100);
    assert_eq!(out["passed"], true);
}

#[test]
fn bench_a_critical_step_out_of_order_caps_the_score() {
    let log = [
        (0, "do:prepare"),
        (1, "do:notify"),
        (2, "do:shutdown"),
        (3, "do:lock"),
        (4, "do:isolate"),
        (5, "do:lock"),
        (6, "do:release"),
        (7, "do:verify"),
    ];
    let out = run(&bench(), seed_for(false), &log);
    // 7 of 7 done, 1 penalty: 6/7 = 86, then capped at 60 for the critical slip.
    assert_eq!(out["score"], 60);
    assert_eq!(out["passed"], false);
    assert_eq!(out["violations"].as_array().unwrap().len(), 1);
}

#[test]
fn bench_inherited_job_must_be_flagged_before_redoing_the_wrong_step() {
    let seed = seed_for(true);
    assert_eq!(plan(&bench(), seed)["inherited"], "no-bleed");
    let good = run(
        &bench(),
        seed,
        &[(0, "flag:release"), (1, "do:release"), (2, "do:verify")],
    );
    assert_eq!(good["score"], 100);
    assert_eq!(good["passed"], true);
    assert_eq!(good["faultId"], "no-bleed");

    let unflagged = run(&bench(), seed, &[(0, "do:release"), (1, "do:verify")]);
    assert_eq!(unflagged["passed"], false);
    assert_eq!(unflagged["score"], 0);
    assert!(unflagged["missedRequired"]
        .as_array()
        .unwrap()
        .contains(&json!("flag:release")));

    let blamed = run(
        &bench(),
        seed,
        &[
            (0, "flag:lock"),
            (1, "flag:release"),
            (2, "do:release"),
            (3, "do:verify"),
        ],
    );
    assert_eq!(blamed["score"], 67); // 3 of 3, less 1 for flagging good work: 2/3
}

// ------------------------------------------------------------- validation

#[test]
fn validator_catches_authoring_mistakes() {
    let check = |mut g: Value, path: &[&str], v: Value| {
        let mut at = &mut g;
        for (i, p) in path.iter().enumerate() {
            if i + 1 == path.len() {
                at[*p] = v.clone();
            } else {
                at = &mut at[*p];
            }
        }
        validate_scenario_json(&g.to_string())
            .unwrap_err()
            .to_string()
    };
    assert!(check(hunt(), &["game", "tags"], json!(2)).contains("tags must be"));
    assert!(check(hunt(), &["game", "spots"], json!([{"id": "a"}])).contains("at least one hazard"));
    assert!(check(conveyor(), &["game", "waves"], json!(9)).contains("waves"));
    assert!(
        check(board(), &["game", "calls"], json!([{"id": "x", "to": "Z"}]))
            .contains("unknown socket")
    );
    assert!(check(
        shift(),
        &["game", "beats"],
        json!([{"id": "b", "choices": ["a", "b"], "correct": "c"}])
    )
    .contains("correct one"));
    assert!(check(bench(), &["game", "criticalCap"], json!(80)).contains("criticalCap"));
    assert!(check(
        bench(),
        &["game", "inherited"],
        json!([{"id": "j", "done": ["notify"], "wrong": "verify"}])
    )
    .contains("isn't"));
    assert!(check(hunt(), &["game", "template"], json!("pinball")).contains("unknown variant"));
    for g in [hunt(), conveyor(), board(), shift(), bench()] {
        validate_scenario_json(&g.to_string()).unwrap();
    }
}

#[test]
fn older_formats_still_replay_without_a_game_block() {
    let scenario =
        json!({"id": "s", "format": 1, "passScore": 50, "steps": [{"id": "a", "points": 1}]});
    let out = run(&scenario, 1, &[(0, "a")]);
    assert_eq!(out["score"], 100);
    assert!(out.get("game").is_none());
}

// ------------------------------------------------------------- Procedure Bench traps + conditions

fn breakout() -> Value {
    json!({
        "id": "l07.breakout", "format": 3, "passScore": 80,
        "game": {
            "template": "procedure_bench", "criticalCap": 60,
            "steps": [
                {"id": "notify"},
                {"id": "isolate", "after": ["notify"], "critical": true},
                {"id": "isolate-unlisted", "onlyWhen": "unlisted-feed", "critical": true},
                {"id": "lock", "after": ["isolate"], "critical": true},
                {"id": "verify", "after": ["lock"], "critical": true}
            ],
            "traps": [{"id": "stop-and-reach", "critical": true}, {"id": "skip-notify"}],
            "conditions": [{"id": "unlisted-feed"}, {"id": "as-documented", "weight": 2}]
        }
    })
}

fn seed_with(condition: &str) -> u64 {
    (0..200)
        .find(|s| plan(&breakout(), *s)["condition"] == condition)
        .unwrap()
}

#[test]
fn bench_condition_decides_which_steps_are_needed() {
    let seed = seed_with("unlisted-feed");
    let short = [
        (0, "do:notify"),
        (1, "do:isolate"),
        (2, "do:lock"),
        (3, "do:verify"),
    ];
    let out = run(&breakout(), seed, &short);
    assert_eq!(out["passed"], false);
    assert_eq!(out["score"], 60); // 4 of 5 is 80, capped for the missed critical step
    assert_eq!(out["faultId"], "unlisted-feed");

    let full = [
        (0, "do:notify"),
        (1, "do:isolate"),
        (2, "do:isolate-unlisted"),
        (3, "do:lock"),
        (4, "do:verify"),
    ];
    assert_eq!(run(&breakout(), seed, &full)["score"], 100);

    let other = seed_with("as-documented");
    assert_eq!(run(&breakout(), other, &short)["score"], 100);
    // Doing a step the job doesn't need costs a point.
    assert_eq!(run(&breakout(), other, &full)["score"], 75);
}

#[test]
fn bench_a_critical_trap_fails_and_a_minor_one_costs_a_point() {
    let seed = seed_with("as-documented");
    let clean = [
        (0, "do:notify"),
        (1, "do:isolate"),
        (2, "do:lock"),
        (3, "do:verify"),
    ];
    let mut minor = vec![(0, "do:skip-notify")];
    minor.extend(clean.iter().map(|(t, s)| (t + 1, *s)));
    let out = run(&breakout(), seed, &minor);
    assert_eq!(out["score"], 75);
    assert!(out["critical"].is_null());

    let out = run(&breakout(), seed, &[(0, "do:stop-and-reach")]);
    assert_eq!(out["critical"], "stop-and-reach");
    assert_eq!(out["passed"], false);
    assert!(run_err(&breakout(), &[(0, "flag:stop-and-reach")]).contains("trap"));
}
