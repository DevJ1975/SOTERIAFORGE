//! Every game file in the course library must validate, and a perfect run of each one
//! (built from its own answer key and the seed's plan) must score 100 and pass. This is
//! what catches an answer key that can't be played: a correct answer that isn't offered,
//! a step that can never be reached, a wave that can't be cleared.

use std::path::{Path, PathBuf};

use forge_sim::{plan_json, replay_json, validate_scenario_json};
use serde_json::{json, Value};

/// Every `<lesson>/games/*.game.json` under each library category. A new category
/// (construction joined general industry with the Focus Four course) goes in the list,
/// so its games get the same "can a perfect run pass" check.
fn library() -> Vec<PathBuf> {
    let library = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../backend/data/library");
    let mut files = vec![];
    for category in ["general-industry", "construction"] {
        for lesson in std::fs::read_dir(library.join(category)).unwrap() {
            let games = lesson.unwrap().path().join("games");
            if let Ok(entries) = std::fs::read_dir(&games) {
                for entry in entries {
                    let path = entry.unwrap().path();
                    if path.to_string_lossy().ends_with(".game.json") {
                        files.push(path);
                    }
                }
            }
        }
    }
    files.sort();
    files
}

fn ids(v: &Value) -> Vec<String> {
    v.as_array()
        .unwrap()
        .iter()
        .map(|x| x.as_str().unwrap().to_string())
        .collect()
}

/// Ordered Shift Call: is this beat on the path, given the answers so far?
fn beat_live(g: &Value, id: &str, answers: &std::collections::BTreeMap<String, String>) -> bool {
    let beat = g["beats"]
        .as_array()
        .unwrap()
        .iter()
        .find(|b| b["id"] == id)
        .unwrap();
    let gate = &beat["after"];
    if gate.is_null() {
        return true;
    }
    let parent = gate["beat"].as_str().unwrap();
    if !beat_live(g, parent, answers) {
        return false;
    }
    match answers.get(parent) {
        None => false,
        Some(chose) => gate["choice"].as_str().is_none_or(|c| c == chose),
    }
}

/// The log a learner who knows the key would make.
fn perfect_log(game: &Value, plan: &Value) -> Vec<String> {
    let g = &game["game"];
    let find = |list: &str, id: &str| -> Value {
        g[list]
            .as_array()
            .unwrap()
            .iter()
            .find(|x| x["id"] == id)
            .unwrap()
            .clone()
    };
    match g["template"].as_str().unwrap() {
        "hazard_hunt" => g["spots"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|s| s["reason"].is_string())
            .map(|s| {
                format!(
                    "tag:{}:{}",
                    s["id"].as_str().unwrap(),
                    s["reason"].as_str().unwrap()
                )
            })
            .collect(),
        "conveyor_sort" => ids(&plan["order"])
            .iter()
            .map(|id| format!("sort:{id}:{}", find("items", id)["to"].as_str().unwrap()))
            .collect(),
        "switchboard" => ids(&plan["order"])
            .iter()
            .map(|id| format!("patch:{id}:{}", find("calls", id)["to"].as_str().unwrap()))
            .collect(),
        "shift_call" => {
            // Ordered games skip beats off the right-answer path.
            let mut answers = std::collections::BTreeMap::new();
            let mut log = vec![];
            for id in ids(&plan["order"]) {
                if !beat_live(g, &id, &answers) {
                    continue;
                }
                let right = find("beats", &id)["correct"].as_str().unwrap().to_string();
                log.push(format!("start:{id}"));
                log.push(format!("answer:{id}:{right}:2"));
                answers.insert(id, right);
            }
            log
        }
        "procedure_bench" => {
            // Steps in play, in an order that respects `after` (repeated passes).
            let condition = plan["condition"].as_str().map(str::to_string);
            let steps: Vec<&Value> = g["steps"]
                .as_array()
                .unwrap()
                .iter()
                .filter(|s| {
                    s["onlyWhen"].is_null()
                        || s["onlyWhen"].as_str().map(str::to_string) == condition
                })
                .collect();
            let mut done: Vec<String> = vec![];
            while done.len() < steps.len() {
                let before = done.len();
                for s in &steps {
                    let id = s["id"].as_str().unwrap().to_string();
                    let ready = s["after"].as_array().is_none_or(|a| {
                        a.iter()
                            .all(|d| done.contains(&d.as_str().unwrap().to_string()))
                    });
                    if ready && !done.contains(&id) {
                        done.push(id);
                    }
                }
                assert!(done.len() > before, "steps can't all be reached");
            }
            assert!(plan["inherited"].is_null(), "use a fresh-job seed");
            done.into_iter().map(|id| format!("do:{id}")).collect()
        }
        other => panic!("unknown template {other}"),
    }
}

#[test]
fn every_library_game_validates_and_a_perfect_run_passes() {
    let files = library();
    assert!(files.len() >= 52, "found {} game files", files.len());
    for path in files {
        let text = std::fs::read_to_string(&path).unwrap();
        validate_scenario_json(&text).unwrap_or_else(|e| panic!("{}: {e}", path.display()));
        let game: Value = serde_json::from_str(&text).unwrap();
        for seed in [1u64, 2, 3, 99, 12_345] {
            let plan: Value =
                serde_json::from_str(&plan_json(&text, &seed.to_string()).unwrap()).unwrap();
            if !plan["inherited"].is_null() {
                continue;
            }
            let steps = perfect_log(&game, &plan);
            let min = game["minDurationMs"].as_u64().unwrap_or(0);
            let gap = min / steps.len().max(1) as u64 + 1000;
            let log: Vec<Value> = steps
                .iter()
                .enumerate()
                .map(|(i, s)| json!({"t": (i as u64 + 1) * gap, "step": s}))
                .collect();
            let out: Value = serde_json::from_str(
                &replay_json(&text, &seed.to_string(), &json!(log).to_string()).unwrap(),
            )
            .unwrap();
            assert_eq!(out["score"], 100, "{} seed {seed}: {out}", path.display());
            assert_eq!(out["passed"], true, "{} seed {seed}: {out}", path.display());
        }
    }
}
