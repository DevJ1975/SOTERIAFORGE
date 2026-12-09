//! Crew games: original team games played live in a Forge Engage session (Forge Immersive
//! phase 7). The server keeps the clock, the answer keys and the scores; these rules are
//! the same wherever they run.
//!
//! - **Hazard Bingo**: every learner gets their own card of hazards from the game's list.
//!   The presenter calls hazards one at a time (showing them in the scene or out loud).
//!   Learners mark what was called; a mark only counts if that hazard has been called, so
//!   the server checks every line. First full line wins, and every line scores.
//! - **Two Safe, One Not**: each round shows three statements; crews find the unsafe one.
//!   Faster right answers score more.
//! - **Safety Tug-of-War**: two crews answer rapid-fire questions. Each crew's share of
//!   right answers per player pulls the rope; the crew that pulls it past its line wins.

use std::collections::BTreeSet;

use serde::{Deserialize, Serialize};

use crate::{DeckError, MAX_CHOICES, MAX_TITLE_CHARS};

pub const MAX_BINGO_ITEMS: usize = 60;
pub const MAX_ROUNDS: usize = 40;
pub const MAX_EXPLAIN_CHARS: usize = 300;
pub const MAX_PULL_TO_WIN: u32 = 20;

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(
    tag = "kind",
    rename_all = "snake_case",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub enum GameSpec {
    HazardBingo {
        title: String,
        items: Vec<BingoItem>,
        /// Cells across and down: 3, 4 or 5.
        #[serde(default = "default_size")]
        size: u8,
    },
    TwoSafeOneNot {
        title: String,
        rounds: Vec<OddRound>,
    },
    TugOfWar {
        title: String,
        questions: Vec<TugQuestion>,
        /// Right answers per player, net of the other crew, that win the pull.
        #[serde(default = "default_pull")]
        pull_to_win: u32,
    },
}

fn default_size() -> u8 {
    4
}

fn default_pull() -> u32 {
    3
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BingoItem {
    pub id: String,
    pub text: String,
}

/// Three statements; `unsafe_index` is the one that isn't safe.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
pub struct OddRound {
    #[serde(default)]
    pub prompt: String,
    pub statements: Vec<String>,
    pub unsafe_index: u8,
    #[serde(default, skip_serializing_if = "String::is_empty")]
    pub explain: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
pub struct TugQuestion {
    pub prompt: String,
    pub options: Vec<String>,
    pub correct_index: u8,
}

fn bad(why: impl Into<String>) -> DeckError {
    DeckError::Invalid(why.into())
}

fn check_text(what: &str, text: &str, max: usize) -> Result<(), DeckError> {
    if text.trim().is_empty() {
        return Err(bad(format!("{what} is empty.")));
    }
    if text.chars().count() > max {
        return Err(bad(format!("{what} is longer than {max} characters.")));
    }
    Ok(())
}

impl GameSpec {
    pub fn title(&self) -> &str {
        match self {
            GameSpec::HazardBingo { title, .. }
            | GameSpec::TwoSafeOneNot { title, .. }
            | GameSpec::TugOfWar { title, .. } => title,
        }
    }

    /// Calls (bingo) or rounds (the others).
    pub fn rounds(&self) -> usize {
        match self {
            GameSpec::HazardBingo { items, .. } => items.len(),
            GameSpec::TwoSafeOneNot { rounds, .. } => rounds.len(),
            GameSpec::TugOfWar { questions, .. } => questions.len(),
        }
    }

    pub fn validate(&self) -> Result<(), DeckError> {
        check_text("The title", self.title(), MAX_TITLE_CHARS)?;
        match self {
            GameSpec::HazardBingo { items, size, .. } => {
                if !(3..=5).contains(size) {
                    return Err(bad("A bingo card is 3, 4 or 5 cells across."));
                }
                let cells = usize::from(*size) * usize::from(*size);
                if items.len() < cells || items.len() > MAX_BINGO_ITEMS {
                    return Err(bad(format!(
                        "A {size}x{size} card needs {cells} to {MAX_BINGO_ITEMS} hazards."
                    )));
                }
                let mut seen = BTreeSet::new();
                for (n, item) in items.iter().enumerate() {
                    if item.id.is_empty() || item.id.len() > 40 {
                        return Err(bad(format!("Hazard {} needs a short id.", n + 1)));
                    }
                    if !seen.insert(item.id.as_str()) {
                        return Err(bad(format!("Hazard id {:?} is used twice.", item.id)));
                    }
                    check_text(&format!("Hazard {}", n + 1), &item.text, 120)?;
                }
            }
            GameSpec::TwoSafeOneNot { rounds, .. } => {
                if rounds.is_empty() || rounds.len() > MAX_ROUNDS {
                    return Err(bad(format!("A game has 1 to {MAX_ROUNDS} rounds.")));
                }
                for (n, round) in rounds.iter().enumerate() {
                    let at = format!("Round {}", n + 1);
                    if round.statements.len() != 3 {
                        return Err(bad(format!("{at} needs exactly three statements.")));
                    }
                    for s in &round.statements {
                        check_text(&format!("{at}: a statement"), s, MAX_TITLE_CHARS)?;
                    }
                    if usize::from(round.unsafe_index) >= 3 {
                        return Err(bad(format!("{at}: pick which statement is unsafe.")));
                    }
                    if round.prompt.chars().count() > MAX_TITLE_CHARS {
                        return Err(bad(format!("{at}: the prompt is too long.")));
                    }
                    if round.explain.chars().count() > MAX_EXPLAIN_CHARS {
                        return Err(bad(format!("{at}: the explanation is too long.")));
                    }
                }
            }
            GameSpec::TugOfWar {
                questions,
                pull_to_win,
                ..
            } => {
                if questions.is_empty() || questions.len() > MAX_ROUNDS {
                    return Err(bad(format!("A game has 1 to {MAX_ROUNDS} questions.")));
                }
                if *pull_to_win == 0 || *pull_to_win > MAX_PULL_TO_WIN {
                    return Err(bad(format!("Pull to win is 1 to {MAX_PULL_TO_WIN}.")));
                }
                for (n, q) in questions.iter().enumerate() {
                    let at = format!("Question {}", n + 1);
                    check_text(&format!("{at}: the question"), &q.prompt, MAX_TITLE_CHARS)?;
                    if q.options.len() < 2 || q.options.len() > MAX_CHOICES {
                        return Err(bad(format!("{at} has 2 to {MAX_CHOICES} answers.")));
                    }
                    for o in &q.options {
                        check_text(&format!("{at}: an answer"), o, 120)?;
                    }
                    if usize::from(q.correct_index) >= q.options.len() {
                        return Err(bad(format!("{at}: pick the right answer.")));
                    }
                }
            }
        }
        Ok(())
    }
}

pub fn parse_game(json: &str) -> Result<GameSpec, DeckError> {
    if json.len() > 256 * 1024 {
        return Err(bad("The game is too large."));
    }
    let spec: GameSpec =
        serde_json::from_str(json).map_err(|e| DeckError::Malformed(format!("Not a game: {e}")))?;
    spec.validate()?;
    Ok(spec)
}

/// Canonical JSON for a valid game.
pub fn normalize_game_json(json: &str) -> Result<String, DeckError> {
    let spec = parse_game(json)?;
    serde_json::to_string(&spec).map_err(|e| DeckError::Malformed(e.to_string()))
}

/// One round as a device sees it. The key (`correct`, `explain`) only with `with_key`
/// (the host, or after the reveal). Bingo calls show the called hazard.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RoundView {
    pub index: usize,
    pub prompt: String,
    pub options: Vec<Choice>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub correct: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub explain: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct Choice {
    pub id: String,
    pub text: String,
}

fn option_id(i: usize) -> String {
    char::from(b'a' + i as u8).to_string()
}

pub fn round_view(spec: &GameSpec, index: usize, with_key: bool) -> Result<RoundView, DeckError> {
    if index >= spec.rounds() {
        return Err(bad("There is no such round."));
    }
    let choices = |texts: &[String]| {
        texts
            .iter()
            .enumerate()
            .map(|(i, t)| Choice {
                id: option_id(i),
                text: t.clone(),
            })
            .collect::<Vec<_>>()
    };
    Ok(match spec {
        GameSpec::HazardBingo { items, .. } => RoundView {
            index,
            prompt: items[index].text.clone(),
            options: vec![Choice {
                id: items[index].id.clone(),
                text: items[index].text.clone(),
            }],
            correct: None,
            explain: None,
        },
        GameSpec::TwoSafeOneNot { rounds, .. } => {
            let r = &rounds[index];
            RoundView {
                index,
                prompt: if r.prompt.is_empty() {
                    "Two are safe. Which one is not?".into()
                } else {
                    r.prompt.clone()
                },
                options: choices(&r.statements),
                correct: with_key.then(|| option_id(usize::from(r.unsafe_index))),
                explain: (with_key && !r.explain.is_empty()).then(|| r.explain.clone()),
            }
        }
        GameSpec::TugOfWar { questions, .. } => {
            let q = &questions[index];
            RoundView {
                index,
                prompt: q.prompt.clone(),
                options: choices(&q.options),
                correct: with_key.then(|| option_id(usize::from(q.correct_index))),
                explain: None,
            }
        }
    })
}

/// `round_view` from and to JSON text.
pub fn round_view_json(spec: &str, index: usize, with_key: bool) -> Result<String, DeckError> {
    let view = round_view(&parse_game(spec)?, index, with_key)?;
    serde_json::to_string(&view).map_err(|e| DeckError::Malformed(e.to_string()))
}

/// Whether `option` is the right answer to round `index` (bingo: never asked).
pub fn is_correct(spec: &GameSpec, index: usize, option: &str) -> Result<bool, DeckError> {
    let view = round_view(spec, index, true)?;
    if !view.options.iter().any(|o| o.id == option) {
        return Err(bad("That is not one of the answers."));
    }
    Ok(view.correct.as_deref() == Some(option))
}

/// SplitMix64: small, fast and the same on every platform.
fn splitmix(state: &mut u64) -> u64 {
    *state = state.wrapping_add(0x9E37_79B9_7F4A_7C15);
    let mut z = *state;
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    z ^ (z >> 31)
}

/// A learner's bingo card: `size * size` hazard ids, row by row. The same seed always
/// gives the same card (the server derives it from the game and the member).
pub fn bingo_card(spec: &GameSpec, seed: u64) -> Result<Vec<String>, DeckError> {
    let GameSpec::HazardBingo { items, size, .. } = spec else {
        return Err(bad("Only Hazard Bingo has cards."));
    };
    let mut ids: Vec<String> = items.iter().map(|i| i.id.clone()).collect();
    let mut state = seed;
    for i in (1..ids.len()).rev() {
        let j = (splitmix(&mut state) % (i as u64 + 1)) as usize;
        ids.swap(i, j);
    }
    ids.truncate(usize::from(*size) * usize::from(*size));
    Ok(ids)
}

/// Full lines (rows, columns and the two diagonals) on a card whose marked cells are
/// `marked` (row by row).
pub fn bingo_lines(size: usize, marked: &[bool]) -> usize {
    if size == 0 || marked.len() != size * size {
        return 0;
    }
    let at = |r: usize, c: usize| marked[r * size + c];
    let rows = (0..size).filter(|&r| (0..size).all(|c| at(r, c))).count();
    let cols = (0..size).filter(|&c| (0..size).all(|r| at(r, c))).count();
    let down = usize::from((0..size).all(|i| at(i, i)));
    let up = usize::from((0..size).all(|i| at(i, size - 1 - i)));
    rows + cols + down + up
}

/// Points for a right answer: `base` at once, falling to half by the end of the window.
pub fn speed_points(base: u32, window_ms: u64, elapsed_ms: u64) -> u32 {
    if window_ms == 0 {
        return base;
    }
    let late = elapsed_ms.min(window_ms) as f64 / window_ms as f64;
    (f64::from(base) * (1.0 - 0.5 * late)).round() as u32
}

/// Where the rope is, from -100 (crew B has won) to 100 (crew A has won). Each crew pulls
/// with its right answers per player, so crew size doesn't decide the game.
pub fn tug_position(
    a_right: u32,
    a_players: u32,
    b_right: u32,
    b_players: u32,
    pull_to_win: u32,
) -> i32 {
    let per = |right: u32, players: u32| {
        if players == 0 {
            0.0
        } else {
            f64::from(right) / f64::from(players)
        }
    };
    let net = per(a_right, a_players) - per(b_right, b_players);
    let position = net / f64::from(pull_to_win.max(1)) * 100.0;
    position.round().clamp(-100.0, 100.0) as i32
}

#[cfg(test)]
mod tests {
    use super::*;

    fn bingo() -> String {
        let items: Vec<String> = (1..=20)
            .map(|n| format!(r#"{{"id":"h{n}","text":"Hazard {n}"}}"#))
            .collect();
        format!(
            r#"{{"kind":"hazard_bingo","title":"Dock bingo","items":[{}]}}"#,
            items.join(",")
        )
    }

    #[test]
    fn bingo_cards_are_stable_and_differ_by_seed() {
        let spec = parse_game(&bingo()).unwrap();
        let a = bingo_card(&spec, 42).unwrap();
        assert_eq!(a.len(), 16);
        assert_eq!(a, bingo_card(&spec, 42).unwrap());
        assert_ne!(a, bingo_card(&spec, 43).unwrap());
        let unique: BTreeSet<_> = a.iter().collect();
        assert_eq!(unique.len(), 16);
    }

    #[test]
    fn bingo_lines_count_rows_columns_and_diagonals() {
        let mut marked = vec![false; 9];
        assert_eq!(bingo_lines(3, &marked), 0);
        for i in [0, 1, 2] {
            marked[i] = true;
        }
        assert_eq!(bingo_lines(3, &marked), 1);
        for i in [4, 8] {
            marked[i] = true;
        }
        assert_eq!(bingo_lines(3, &marked), 2);
        assert_eq!(bingo_lines(3, &[true; 9]), 8);
        assert_eq!(bingo_lines(3, &[true; 4]), 0);
    }

    #[test]
    fn two_safe_one_not_hides_the_key_until_asked() {
        let spec = parse_game(
            r#"{"kind":"two_safe_one_not","title":"Docks","rounds":[
                {"statements":["Chock the wheels","Walk under the load","Sound the horn"],
                 "unsafeIndex":1,"explain":"Never walk under a raised load."}]}"#,
        )
        .unwrap();
        let open = round_view(&spec, 0, false).unwrap();
        assert_eq!(open.correct, None);
        assert_eq!(open.explain, None);
        assert_eq!(open.options[1].id, "b");
        let shown = round_view(&spec, 0, true).unwrap();
        assert_eq!(shown.correct.as_deref(), Some("b"));
        assert!(is_correct(&spec, 0, "b").unwrap());
        assert!(!is_correct(&spec, 0, "a").unwrap());
        assert!(is_correct(&spec, 0, "z").is_err());
        assert!(round_view(&spec, 1, false).is_err());
    }

    #[test]
    fn bad_games_are_refused_with_a_reason() {
        let few = r#"{"kind":"hazard_bingo","title":"T","items":[{"id":"a","text":"A"}]}"#;
        assert!(parse_game(few)
            .unwrap_err()
            .to_string()
            .contains("needs 16"));
        let two = r#"{"kind":"two_safe_one_not","title":"T","rounds":[{"statements":["a","b"],"unsafeIndex":0}]}"#;
        assert!(parse_game(two).unwrap_err().to_string().contains("three"));
        let extra = r#"{"kind":"tug_of_war","title":"T","questions":[],"cheat":1}"#;
        assert!(matches!(parse_game(extra), Err(DeckError::Malformed(_))));
        let key = r#"{"kind":"tug_of_war","title":"T","questions":[{"prompt":"Q","options":["a","b"],"correctIndex":2}]}"#;
        assert!(parse_game(key)
            .unwrap_err()
            .to_string()
            .contains("right answer"));
    }

    #[test]
    fn speed_and_rope() {
        assert_eq!(speed_points(100, 10_000, 0), 100);
        assert_eq!(speed_points(100, 10_000, 10_000), 50);
        assert_eq!(speed_points(100, 10_000, 99_000), 50);
        assert_eq!(tug_position(3, 3, 0, 5, 3), 33);
        assert_eq!(tug_position(9, 3, 0, 5, 3), 100);
        assert_eq!(tug_position(0, 0, 6, 2, 3), -100);
        assert_eq!(tug_position(4, 4, 8, 8, 3), 0);
    }

    #[test]
    fn normalize_round_trips() {
        let json = normalize_game_json(&bingo()).unwrap();
        assert!(json.contains(r#""size":4"#));
        assert_eq!(normalize_game_json(&json).unwrap(), json);
    }
}
