//! Spell checking for the publish checklist, so a typo is caught before learners (and
//! the narration voice) read it.
//!
//! American English, from the SCOWL Hunspell dictionary in `dict/` (see
//! `dict/LICENSE-SCOWL.txt`), checked with `spellbook`. Safety terms that aren't in a
//! general dictionary are allowed below; a tenant can add its own words (product and
//! site names) through `CheckContext::extra_words`.

use std::collections::BTreeSet;
use std::sync::OnceLock;

use spellbook::Dictionary;

const AFF: &str = include_str!("../dict/en_US.aff");
const DIC: &str = include_str!("../dict/en_US.dic");

/// Words common in safety training that the general dictionary lacks. Lower case.
const SAFETY_WORDS: &[&str] = &[
    "lockout",
    "tagout",
    "lockouts",
    "tagouts",
    "forklift",
    "forklifts",
    "hazmat",
    "respirator",
    "respirators",
    "earplugs",
    "hardhat",
    "hardhats",
    "toolbox",
    "signage",
    "ergonomic",
    "ergonomics",
    "loto",
    "ppe",
    "osha",
    "ansi",
    "nfpa",
    "msds",
    "sds",
    "ghs",
    "niosh",
    "epa",
    "dot",
    "aed",
    "cpr",
    "jsa",
    "jha",
    "ehs",
    "hse",
    "iso",
    "lel",
    "pel",
    "twa",
    "stel",
    "idlh",
    "gfci",
    "arc",
    "flashpoint",
    "flammables",
    "combustibles",
    "deenergize",
    "deenergized",
    "deenergizing",
    "reenergize",
    "reenergized",
    "subcontractor",
    "subcontractors",
    "walkway",
    "walkways",
    "workstation",
    "workstations",
    "checklist",
    "checklists",
    "onboarding",
    "email",
    "emails",
    "online",
    "app",
    "apps",
    "login",
    "logout",
    "wifi",
    "covid",
];

pub(crate) fn dictionary() -> &'static Dictionary {
    static DICT: OnceLock<Dictionary> = OnceLock::new();
    DICT.get_or_init(|| Dictionary::new(AFF, DIC).expect("the bundled dictionary parses"))
}

/// Should this token be checked at all? Skips numbers, codes, acronyms and CamelCase.
fn checkable(word: &str) -> bool {
    let letters = word.chars().filter(|c| c.is_alphabetic()).count();
    if letters < 2 || word.chars().any(|c| c.is_ascii_digit()) {
        return false;
    }
    // Any capital after the first letter: an acronym, a code or a brand (PPE, iPad).
    !word.chars().skip(1).any(char::is_uppercase)
}

fn words(text: &str) -> impl Iterator<Item = &str> {
    text.split(|c: char| !(c.is_alphanumeric() || c == '\'' || c == '’'))
        .map(|w| w.trim_matches(|c| c == '\'' || c == '’'))
        .filter(|w| !w.is_empty())
}

fn strip_possessive(word: &str) -> &str {
    word.strip_suffix("'s")
        .or_else(|| word.strip_suffix("’s"))
        .unwrap_or(word)
}

/// Misspelled words in `text`, in order of first appearance, without repeats.
pub fn misspelled(text: &str, extra: &BTreeSet<String>) -> Vec<String> {
    let dict = dictionary();
    let mut seen = BTreeSet::new();
    let mut out = Vec::new();
    for raw in words(text) {
        let word = strip_possessive(raw);
        if !checkable(word) {
            continue;
        }
        let lower = word.to_lowercase();
        if SAFETY_WORDS.contains(&lower.as_str()) || extra.contains(&lower) {
            continue;
        }
        let normalized = word.replace('’', "'");
        if dict.check(&normalized) || !seen.insert(lower) {
            continue;
        }
        out.push(word.to_string());
    }
    out
}

/// The dictionary's best guess for `word`, if it has one.
pub fn suggestion(word: &str) -> Option<String> {
    let mut out = Vec::new();
    dictionary().suggest(word, &mut out);
    out.into_iter().next()
}
