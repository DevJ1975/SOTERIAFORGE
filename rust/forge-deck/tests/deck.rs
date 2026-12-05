use forge_deck::{
    check, check_json, normalize_json, parse, stats, video_host, CheckContext, DeckError, Severity,
    VideoHost, MAX_SLIDES,
};
use serde_json::json;

const PIC: &str = "asset:0f8fad5b-d9cb-469f-a165-70867728950e";
const GAME: &str = "7c9e6679-7425-40de-944b-e07fc1f90ae7";

fn sample() -> serde_json::Value {
    json!({
        "format": 1,
        "slides": [
            {"id": "s1", "title": "Ladder safety", "layout": "title",
             "narration": {"script": "Five minutes on ladders.", "voice": "calm"}},
            {"id": "s2", "title": "Three points of contact", "layout": "media_left",
             "narration": {"script": "Two hands and a foot, or two feet and a hand."},
             "blocks": [
                {"type": "text", "id": "b1", "text": "Face the ladder when you climb."},
                {"type": "picture", "id": "b2", "assetRef": PIC, "alt": "A worker facing a ladder"},
                {"type": "video", "id": "b3", "url": "https://vimeo.com/123456", "mustFinish": true}
             ]},
            {"id": "s3", "title": "Quick check", "layout": "activity",
             "narration": {"script": "Answer this one."},
             "blocks": [
                {"type": "check", "id": "b4", "questionId": "q1"},
                {"type": "game", "id": "b5", "gameId": GAME},
                {"type": "callout", "id": "b6", "tone": "hazard", "text": "Never stand on the top step."},
                {"type": "acknowledge", "id": "b7", "text": "I understand."}
             ]}
        ]
    })
}

fn issues(deck: serde_json::Value) -> Vec<(Severity, &'static str)> {
    let deck = parse(&deck.to_string()).expect("parses");
    check(&deck, &CheckContext::default())
        .into_iter()
        .map(|i| (i.severity, i.code))
        .collect()
}

#[test]
fn a_complete_deck_parses_and_has_no_issues() {
    assert_eq!(issues(sample()), vec![]);
}

#[test]
fn normalize_round_trips_and_drops_defaults() {
    let once = normalize_json(&sample().to_string()).unwrap();
    let twice = normalize_json(&once).unwrap();
    assert_eq!(once, twice);
    assert!(!once.contains("\"hidden\""));
    assert!(once.contains("\"mustFinish\":true"));
}

#[test]
fn unknown_fields_and_block_types_are_refused() {
    let mut d = sample();
    d["slides"][0]["colour"] = json!("red");
    assert!(matches!(
        parse(&d.to_string()),
        Err(DeckError::Malformed(_))
    ));
    let mut d = sample();
    d["slides"][1]["blocks"][0] = json!({"type": "html", "id": "x", "html": "<script>"});
    assert!(matches!(
        parse(&d.to_string()),
        Err(DeckError::Malformed(_))
    ));
}

#[test]
fn future_and_missing_format_versions_are_refused() {
    let mut d = sample();
    d["format"] = json!(2);
    assert!(matches!(parse(&d.to_string()), Err(DeckError::Invalid(_))));
    let mut d = sample();
    d.as_object_mut().unwrap().remove("format");
    assert!(matches!(
        parse(&d.to_string()),
        Err(DeckError::Malformed(_))
    ));
}

#[test]
fn ids_must_be_unique_across_slides_and_blocks() {
    let mut d = sample();
    d["slides"][2]["blocks"][0]["id"] = json!("s1");
    let err = parse(&d.to_string()).unwrap_err();
    assert!(err.to_string().contains("used twice"), "{err}");
}

#[test]
fn ids_are_short_and_plain() {
    let mut d = sample();
    d["slides"][0]["id"] = json!("a b");
    assert!(parse(&d.to_string()).is_err());
}

#[test]
fn limits_are_enforced() {
    let slides: Vec<_> = (0..=MAX_SLIDES)
        .map(|n| json!({"id": format!("s{n}"), "title": "x"}))
        .collect();
    let err = parse(&json!({"format": 1, "slides": slides}).to_string()).unwrap_err();
    assert!(err.to_string().contains("at most"));

    let mut d = sample();
    d["slides"][1]["blocks"][0]["text"] = json!("x".repeat(4_001));
    assert!(parse(&d.to_string()).is_err());

    let mut d = sample();
    d["slides"][1]["blocks"][0]["text"] = json!("bell\u{7}");
    assert!(parse(&d.to_string()).is_err());
}

#[test]
fn pictures_must_be_tenant_assets() {
    let mut d = sample();
    d["slides"][1]["blocks"][1]["assetRef"] = json!("https://evil.example/x.png");
    assert!(parse(&d.to_string()).is_err());
}

#[test]
fn games_must_be_ids() {
    let mut d = sample();
    d["slides"][2]["blocks"][1]["gameId"] = json!("../etc");
    assert!(parse(&d.to_string()).is_err());
}

#[test]
fn video_hosts() {
    assert_eq!(video_host("https://vimeo.com/123"), Some(VideoHost::Vimeo));
    assert_eq!(
        video_host("https://player.vimeo.com/video/123"),
        Some(VideoHost::Vimeo)
    );
    assert_eq!(video_host("https://VIMEO.com/123"), Some(VideoHost::Vimeo));
    assert_eq!(video_host("https://youtu.be/abc"), Some(VideoHost::Youtube));
    for bad in [
        "http://vimeo.com/123",
        "https://vimeo.com.evil.example/1",
        "https://vimeo.com@evil.example/1",
        "https://vimeo.com:8443/1",
        "https://www.dropbox.com/s/x/video.mp4",
        "javascript:alert(1)",
        "https://vimeo.com/1 2",
    ] {
        assert_eq!(video_host(bad), None, "{bad}");
    }
}

#[test]
fn other_video_links_do_not_parse() {
    let mut d = sample();
    d["slides"][1]["blocks"][2]["url"] = json!("https://www.dropbox.com/s/x/v.mp4");
    assert!(parse(&d.to_string()).is_err());
}

#[test]
fn the_checklist_finds_what_to_fix() {
    let mut d = sample();
    d["slides"][1]["title"] = json!("  ");
    d["slides"][1]["blocks"][1]["alt"] = json!("");
    d["slides"][1]["blocks"][2]["url"] = json!("");
    d["slides"][2]["blocks"][2]["text"] = json!("");
    assert_eq!(
        issues(d),
        vec![
            (Severity::Blocker, "missing_title"),
            (Severity::Blocker, "missing_alt"),
            (Severity::Blocker, "video_missing"),
            (Severity::Warning, "empty_text"),
        ]
    );
}

#[test]
fn youtube_is_a_warning_not_a_blocker() {
    let mut d = sample();
    d["slides"][1]["blocks"][2]["url"] = json!("https://www.youtube.com/watch?v=abcdefghijk");
    assert_eq!(issues(d), vec![(Severity::Warning, "youtube_link")]);
}

#[test]
fn an_empty_picture_slot_blocks() {
    let mut d = sample();
    d["slides"][1]["blocks"][1]["assetRef"] = json!("");
    assert_eq!(issues(d), vec![(Severity::Blocker, "picture_missing")]);
}

#[test]
fn hidden_slides_are_not_checked_and_an_all_hidden_deck_blocks() {
    let mut d = sample();
    d["slides"][1]["title"] = json!("");
    d["slides"][1]["hidden"] = json!(true);
    assert_eq!(issues(d.clone()), vec![]);
    for n in 0..3 {
        d["slides"][n]["hidden"] = json!(true);
    }
    assert_eq!(issues(d), vec![(Severity::Blocker, "empty_deck")]);
}

#[test]
fn some_slides_without_voice_is_a_warning() {
    let mut d = sample();
    d["slides"][2].as_object_mut().unwrap().remove("narration");
    assert_eq!(issues(d), vec![(Severity::Warning, "missing_voice")]);
}

#[test]
fn a_deck_with_no_voice_at_all_is_fine() {
    let mut d = sample();
    for n in 0..3 {
        d["slides"][n].as_object_mut().unwrap().remove("narration");
    }
    assert_eq!(issues(d), vec![]);
}

#[test]
fn too_much_text_is_a_warning() {
    let mut d = sample();
    d["slides"][1]["blocks"][0]["text"] = json!("word ".repeat(130));
    assert_eq!(issues(d), vec![(Severity::Warning, "too_much_text")]);
}

#[test]
fn context_catches_deleted_and_unanswered_questions_and_games() {
    let deck = parse(&sample().to_string()).unwrap();
    let ctx: CheckContext = serde_json::from_value(json!({
        "questionIds": ["q2"], "gameIds": []
    }))
    .unwrap();
    let codes: Vec<_> = check(&deck, &ctx).into_iter().map(|i| i.code).collect();
    assert_eq!(codes, vec!["question_missing", "game_missing"]);

    let ctx: CheckContext =
        serde_json::from_value(json!({"questionIds": ["q1"], "unansweredQuestionIds": ["q1"]}))
            .unwrap();
    let issues = check(&deck, &ctx);
    assert_eq!(issues.len(), 1);
    assert_eq!(issues[0].code, "question_unanswered");
    assert_eq!(issues[0].slide_id.as_deref(), Some("s3"));
    assert_eq!(issues[0].block_id.as_deref(), Some("b4"));
    assert!(issues[0].message.starts_with("Slide 3: "));
}

#[test]
fn check_json_speaks_camel_case() {
    let mut d = sample();
    d["slides"][1]["blocks"][1]["alt"] = json!("");
    let out: serde_json::Value =
        serde_json::from_str(&check_json(&d.to_string(), "").unwrap()).unwrap();
    assert_eq!(out[0]["severity"], "blocker");
    assert_eq!(out[0]["code"], "missing_alt");
    assert_eq!(out[0]["slideId"], "s2");
    assert_eq!(out[0]["blockId"], "b2");
}

#[test]
fn stats_count_narration_and_time() {
    let deck = parse(&sample().to_string()).unwrap();
    let s = stats(&deck);
    assert_eq!(s.slides, 3);
    assert_eq!(s.narrated_slides, 3);
    assert_eq!(
        s.narration_chars,
        "Five minutes on ladders.".len()
            + "Two hands and a foot, or two feet and a hand.".len()
            + "Answer this one.".len()
    );
    assert_eq!((s.questions, s.videos, s.pictures), (1, 1, 1));
    assert_eq!(s.estimated_minutes, 2);
}
