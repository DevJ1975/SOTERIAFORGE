//! Golden cases for the C# mirror of the game rulebooks
//! (games/forge-unity/Packages/com.soteriaforge.core/Runtime/Games/ForgeGame.cs).
//!
//! Every library game, under two seeds, with a perfect log and a messy one, plus the
//! cases the library lacks (inherited jobs, STOP windows). The test fails if the fixture
//! file is out of date; regenerate it with
//! `FORGE_WRITE_FIXTURES=1 cargo test -p forge-sim --test unity_fixtures`.

use std::path::{Path, PathBuf};

use forge_sim::{plan_json, replay_json};
use serde_json::{json, Value};

fn root() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../..")
}

fn fixture_path() -> PathBuf {
    root().join("games/forge-unity/Packages/com.soteriaforge.core/Tests/Editor/Fixtures/forge-games-golden.json")
}

fn library() -> Vec<(String, Value)> {
    let dir = root().join("backend/data/library/general-industry");
    let mut out = vec![];
    let mut lessons: Vec<_> = std::fs::read_dir(&dir)
        .unwrap()
        .map(|e| e.unwrap().path())
        .collect();
    lessons.sort();
    for lesson in lessons {
        let Ok(entries) = std::fs::read_dir(lesson.join("games")) else {
            continue;
        };
        let mut files: Vec<_> = entries.map(|e| e.unwrap().path()).collect();
        files.sort();
        for f in files {
            if f.to_string_lossy().ends_with(".game.json") {
                let v: Value = serde_json::from_str(&std::fs::read_to_string(&f).unwrap()).unwrap();
                out.push((v["id"].as_str().unwrap().to_string(), v));
            }
        }
    }
    out
}

fn extras() -> Vec<(String, Value)> {
    vec![
        (
            "extra.shift".into(),
            json!({
                "id": "extra.shift", "format": 3, "passScore": 100, "parTimeMs": 20000,
                "game": {"template": "shift_call", "beats": [
                    {"id": "drill", "choices": ["keep", "evacuate", "check"], "correct": "evacuate", "critical": true, "stopWindow": [2000, 6000]},
                    {"id": "phone", "choices": ["run-in", "stay", "ask"], "correct": "stay", "stopWindow": [500, 1500]},
                    {"id": "spill", "choices": ["mop", "report"], "correct": "report"}
                ]}
            }),
        ),
        (
            // A role-play episode: story order and `after` branches. The messy log takes
            // the wrong branch at the edge, so both paths are covered.
            "extra.story".into(),
            json!({
                "id": "extra.story", "format": 3, "passScore": 80, "parTimeMs": 30000,
                "game": {"template": "shift_call", "ordered": true, "beats": [
                    {"id": "boss", "choices": ["ok", "ask"], "correct": "ask"},
                    {"id": "edge", "choices": ["step-back", "go-up", "wait"], "correct": "step-back", "critical": true},
                    {"id": "report", "choices": ["tell", "skip"], "correct": "tell", "after": {"beat": "edge", "choice": "step-back"}},
                    {"id": "near-miss", "choices": ["stop", "keep"], "correct": "stop", "after": {"beat": "edge", "choice": "go-up"}},
                    {"id": "ladder", "choices": ["reset", "climb"], "correct": "reset", "after": {"beat": "edge"}, "stopWindow": [500, 4000]}
                ]}
            }),
        ),
        (
            "extra.bench".into(),
            json!({
                "id": "extra.bench", "format": 3, "passScore": 80, "parTimeMs": 10000, "minDurationMs": 2000,
                "game": {"template": "procedure_bench", "criticalCap": 60,
                    "steps": [
                        {"id": "prepare"}, {"id": "notify", "after": ["prepare"]},
                        {"id": "isolate", "after": ["notify"], "critical": true},
                        {"id": "extra-feed", "onlyWhen": "unlisted", "critical": true},
                        {"id": "lock", "after": ["isolate"], "critical": true},
                        {"id": "release", "after": ["lock"], "critical": true},
                        {"id": "verify", "after": ["release"], "critical": true}],
                    "traps": [{"id": "reach-in", "critical": true}, {"id": "skip-tag"}],
                    "conditions": [{"id": "unlisted"}, {"id": "as-documented", "weight": 2}],
                    "inherited": [{"id": "no-bleed", "done": ["prepare", "notify", "isolate", "lock"], "wrong": "release"}]}
            }),
        ),
    ]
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

fn strs(v: &Value) -> Vec<String> {
    v.as_array()
        .map(|a| a.iter().map(|x| x.as_str().unwrap().to_string()).collect())
        .unwrap_or_default()
}

fn find<'a>(g: &'a Value, list: &str, id: &str) -> &'a Value {
    g[list]
        .as_array()
        .unwrap()
        .iter()
        .find(|x| x["id"] == id)
        .unwrap()
}

/// A wrong pick from `options`, other than `right`.
fn other(options: &[String], right: &str) -> String {
    options.iter().find(|o| *o != right).unwrap().clone()
}

fn bench_order(g: &Value, condition: Option<&str>, pre: &[String]) -> Vec<String> {
    let steps: Vec<&Value> = g["steps"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|s| s["onlyWhen"].is_null() || s["onlyWhen"].as_str() == condition)
        .filter(|s| !pre.contains(&s["id"].as_str().unwrap().to_string()))
        .collect();
    let mut done: Vec<String> = pre.to_vec();
    let mut order = vec![];
    while order.len() < steps.len() {
        for s in &steps {
            let id = s["id"].as_str().unwrap().to_string();
            if done.contains(&id) {
                continue;
            }
            if strs(&s["after"]).iter().all(|d| done.contains(d)) {
                done.push(id.clone());
                order.push(id);
            }
        }
    }
    order
}

fn log_for(game: &Value, plan: &Value, messy: bool) -> Vec<String> {
    let g = &game["game"];
    match g["template"].as_str().unwrap() {
        "hazard_hunt" => {
            let reasons = strs(&g["reasons"]);
            let mut log = vec![];
            let mut hazard = 0;
            for s in g["spots"].as_array().unwrap() {
                let id = s["id"].as_str().unwrap();
                if let Some(r) = s["reason"].as_str() {
                    hazard += 1;
                    if messy && hazard == 2 {
                        continue;
                    } // missed
                    let pick = if messy && hazard % 3 == 1 {
                        other(&reasons, r)
                    } else {
                        r.to_string()
                    };
                    log.push(format!("tag:{id}:{pick}"));
                }
            }
            if messy {
                if let Some(decoy) = g["spots"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .find(|s| s["reason"].is_null())
                {
                    log.push(format!(
                        "tag:{}:{}",
                        decoy["id"].as_str().unwrap(),
                        reasons[0]
                    ));
                }
            }
            log
        }
        "conveyor_sort" => {
            let bins = strs(&g["bins"]);
            let order = strs(&plan["order"]);
            let mut log = vec![];
            let hold = messy && g["holdSlots"].as_u64().unwrap_or(0) > 0;
            if hold {
                log.push(format!("hold:{}", order[0]));
            }
            for (i, id) in order.iter().enumerate() {
                if hold && i == 0 {
                    continue;
                }
                let to = find(g, "items", id)["to"].as_str().unwrap();
                if messy && i == order.len() - 1 {
                    log.push(format!("miss:{id}"));
                    continue;
                }
                let bin = if messy && i % 3 == 2 {
                    other(&bins, to)
                } else {
                    to.to_string()
                };
                log.push(format!("sort:{id}:{bin}"));
            }
            if hold {
                let to = find(g, "items", &order[0])["to"].as_str().unwrap();
                log.push(format!("sort:{}:{to}", order[0]));
            }
            log
        }
        "switchboard" => {
            let sockets = strs(&g["sockets"]);
            let order = strs(&plan["order"]);
            order
                .iter()
                .enumerate()
                .map(|(i, id)| {
                    let to = find(g, "calls", id)["to"].as_str().unwrap();
                    if messy && i == order.len() - 1 {
                        format!("drop:{id}")
                    } else if messy && i % 3 == 1 {
                        format!("patch:{id}:{}", other(&sockets, to))
                    } else {
                        format!("patch:{id}:{to}")
                    }
                })
                .collect()
        }
        "shift_call" => {
            let order = strs(&plan["order"]);
            let mut log = vec![];
            let mut answers = std::collections::BTreeMap::new();
            // Ordered games: only beats on the path the picks so far have taken. The
            // index counts played beats, so a flat game's log is what it always was.
            let mut i = 0usize;
            for id in order.iter() {
                if !beat_live(g, id, &answers) {
                    continue;
                }
                let beat = find(g, "beats", id);
                let right = beat["correct"].as_str().unwrap();
                log.push(format!("start:{id}"));
                if messy || i == 0 {
                    log.push(format!("stop:{id}"));
                }
                let pick = if messy && i % 2 == 1 {
                    other(&strs(&beat["choices"]), right)
                } else {
                    right.to_string()
                };
                log.push(format!("answer:{id}:{pick}:{}", i % 3 + 1));
                answers.insert(id.clone(), pick);
                i += 1;
            }
            log
        }
        "procedure_bench" => {
            let job = plan["inherited"].as_str().and_then(|j| {
                g["inherited"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .find(|x| x["id"] == j)
            });
            let pre = job.map(|j| strs(&j["done"])).unwrap_or_default();
            let order = bench_order(g, plan["condition"].as_str(), &pre);
            let mut log = vec![];
            if let Some(j) = job {
                if messy {
                    log.push(format!("flag:{}", pre[0]));
                }
                log.push(format!("flag:{}", j["wrong"].as_str().unwrap()));
            }
            if messy {
                if let Some(t) = g["traps"]
                    .as_array()
                    .and_then(|t| t.iter().find(|t| t["critical"] != true))
                {
                    log.push(format!("do:{}", t["id"].as_str().unwrap()));
                }
                log.push(format!("do:{}", order.last().unwrap()));
                for id in &order[..order.len() - 1] {
                    log.push(format!("do:{id}"));
                }
                // a step not in play, if there is one
                if let Some(s) = g["steps"].as_array().unwrap().iter().find(|s| {
                    s["onlyWhen"].is_string()
                        && s["onlyWhen"].as_str() != plan["condition"].as_str()
                }) {
                    log.push(format!("do:{}", s["id"].as_str().unwrap()));
                }
            } else {
                for id in &order {
                    log.push(format!("do:{id}"));
                }
            }
            log
        }
        t => panic!("{t}"),
    }
}

fn cases() -> Value {
    let mut out = vec![];
    let library = library()
        .into_iter()
        .map(|(n, g)| (n, g, vec![1u64, 42, 7_777]));
    // Extras get more seeds so every inherited job and condition comes up.
    let extras = extras().into_iter().map(|(n, g)| {
        // A story isn't shuffled, so two seeds cover it.
        let seeds = if g["game"]["ordered"] == true {
            vec![1u64, 42]
        } else {
            vec![1u64, 2, 3, 4, 5, 6, 42, 7_777]
        };
        (n, g, seeds)
    });
    for (name, game, seeds) in library.chain(extras) {
        for seed in seeds {
            let text = game.to_string();
            let plan: Value =
                serde_json::from_str(&plan_json(&text, &seed.to_string()).unwrap()).unwrap();
            for messy in [false, true] {
                let steps = log_for(&game, &plan, messy);
                let gap = if messy { 700 } else { 1500 };
                let log: Vec<Value> = steps
                    .iter()
                    .enumerate()
                    .map(|(i, s)| json!({"t": (i as u64 + 1) * gap, "step": s}))
                    .collect();
                let out_text = replay_json(&text, &seed.to_string(), &json!(log).to_string())
                    .unwrap_or_else(|e| panic!("{name} seed {seed} messy {messy}: {e}"));
                let o: Value = serde_json::from_str(&out_text).unwrap();
                out.push(json!({
                    "name": format!("{name} seed {seed}{}", if messy { " messy" } else { "" }),
                    "game": game, "seed": seed.to_string(), "log": log, "plan": plan,
                    "outcome": {
                        "score": o["score"], "passed": o["passed"], "critical": o["critical"],
                        "missedRequired": o["missedRequired"], "tooFast": o["tooFast"],
                        "faultId": o["faultId"], "mistakes": o["strikes"],
                        "timeBonus": o["game"]["timeBonus"], "hats": o["game"]["hats"],
                        "arcadePoints": o["game"]["arcadePoints"], "items": o["game"]["items"],
                    }
                }));
            }
        }
    }
    json!({"rulesVersion": forge_sim::RULES_VERSION, "cases": out})
}

#[test]
fn unity_fixture_is_current() {
    let fresh = serde_json::to_string_pretty(&cases()).unwrap() + "\n";
    let path = fixture_path();
    if std::env::var_os("FORGE_WRITE_FIXTURES").is_some() {
        std::fs::create_dir_all(path.parent().unwrap()).unwrap();
        std::fs::write(&path, fresh).unwrap();
        return;
    }
    let on_disk = std::fs::read_to_string(&path).unwrap_or_default();
    assert!(on_disk == fresh, "{} is out of date: run FORGE_WRITE_FIXTURES=1 cargo test -p forge-sim --test unity_fixtures", path.display());
}
