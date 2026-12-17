//! Behaviour tests for the live classroom rules. Each test names the classroom situation
//! it protects, so a failure reads like a broken promise to a trainer.

use forge_live::*;

fn person(id: &str, crew: Option<&str>) -> Present {
    Present {
        id: id.to_string(),
        crew: crew.map(str::to_string),
    }
}

// ---------------------------------------------------------------- media policy

/// The shared case table the Django mirror (backend/apps/engage/room.py) also runs, so
/// the two implementations of "who may publish what" can never disagree.
#[test]
fn shared_policy_cases_match_the_django_mirror() {
    #[derive(serde::Deserialize)]
    struct Case {
        name: String,
        policy: MediaPolicy,
        role: Role,
        #[serde(rename = "override")]
        person: Override,
        called_on: bool,
        sources: Vec<Source>,
    }
    #[derive(serde::Deserialize)]
    struct Table {
        cases: Vec<Case>,
    }
    let table: Table = serde_json::from_str(include_str!("vectors/policy.json")).unwrap();
    assert!(table.cases.len() >= 10, "the shared table lost its cases");
    for case in table.cases {
        assert_eq!(
            allowed_sources(&case.policy, case.role, &case.person, case.called_on),
            case.sources,
            "{}",
            case.name
        );
    }
}

#[test]
fn trainers_can_always_talk_and_share_even_with_mics_off() {
    let policy = MediaPolicy {
        mic: MicPolicy::Off,
        camera: CameraPolicy::Off,
        screen: ScreenPolicy::TrainersOnly,
    };
    let blocked = Override {
        mic: Some(false),
        camera: Some(false),
        screen: Some(false),
    };
    for role in [Role::Host, Role::Cohost] {
        assert_eq!(
            allowed_sources(&policy, role, &blocked, false),
            vec![
                Source::Camera,
                Source::Microphone,
                Source::ScreenShare,
                Source::ScreenShareAudio
            ]
        );
    }
}

#[test]
fn observers_never_publish_even_when_allowed() {
    let open = MediaPolicy {
        screen: ScreenPolicy::Everyone,
        ..MediaPolicy::default()
    };
    let allowed = Override {
        mic: Some(true),
        camera: Some(true),
        screen: Some(true),
    };
    assert!(allowed_sources(&open, Role::Observer, &allowed, true).is_empty());
}

#[test]
fn default_class_lets_learners_use_mic_and_camera_but_not_share() {
    let sources = allowed_sources(
        &MediaPolicy::default(),
        Role::Learner,
        &Override::default(),
        false,
    );
    assert_eq!(sources, vec![Source::Camera, Source::Microphone]);
}

#[test]
fn hands_only_means_only_the_person_called_on_can_unmute() {
    let policy = MediaPolicy {
        mic: MicPolicy::HandsOnly,
        ..MediaPolicy::default()
    };
    let waiting = allowed_sources(&policy, Role::Learner, &Override::default(), false);
    let called = allowed_sources(&policy, Role::Learner, &Override::default(), true);
    assert!(!waiting.contains(&Source::Microphone));
    assert!(called.contains(&Source::Microphone));
}

#[test]
fn a_per_person_override_beats_the_class_policy_both_ways() {
    let mics_off = MediaPolicy {
        mic: MicPolicy::Off,
        ..MediaPolicy::default()
    };
    let let_maria_talk = Override {
        mic: Some(true),
        screen: Some(true),
        ..Override::default()
    };
    let sources = allowed_sources(&mics_off, Role::Learner, &let_maria_talk, false);
    assert!(sources.contains(&Source::Microphone));
    // Screen-share audio always travels with screen share.
    assert!(sources.contains(&Source::ScreenShare));
    assert!(sources.contains(&Source::ScreenShareAudio));

    let block_one = Override {
        camera: Some(false),
        ..Override::default()
    };
    let sources = allowed_sources(&MediaPolicy::default(), Role::Learner, &block_one, false);
    assert!(!sources.contains(&Source::Camera));
}

#[test]
fn policy_reads_the_json_the_server_stores() {
    let policy: MediaPolicy = serde_json::from_str(r#"{"mic": "hands_only"}"#).unwrap();
    assert_eq!(policy.mic, MicPolicy::HandsOnly);
    assert_eq!(policy.camera, CameraPolicy::Allowed);
    assert_eq!(
        serde_json::to_string(&Source::ScreenShareAudio).unwrap(),
        r#""screen_share_audio""#
    );
}

// ---------------------------------------------------------------- breakouts

#[test]
fn each_crew_gets_its_own_room() {
    let people = [
        person("a1", Some("alpha")),
        person("b1", Some("bravo")),
        person("a2", Some("alpha")),
        person("b2", Some("bravo")),
    ];
    let plan = plan_breakouts(&people, BreakoutMode::ByCrew);
    assert_eq!(plan.rooms.len(), 2);
    assert_eq!(plan.rooms[0].crew.as_deref(), Some("alpha"));
    assert_eq!(plan.rooms[0].members, vec!["a1", "a2"]);
    assert_eq!(plan.rooms[1].members, vec!["b1", "b2"]);
    assert!(plan.merged_crews.is_empty());
}

#[test]
fn nobody_sits_alone_a_lone_crew_member_joins_the_smallest_room() {
    let people = [
        person("a1", Some("alpha")),
        person("a2", Some("alpha")),
        person("a3", Some("alpha")),
        person("b1", Some("bravo")),
        person("b2", Some("bravo")),
        person("c1", Some("charlie")),
    ];
    let plan = plan_breakouts(&people, BreakoutMode::ByCrew);
    assert_eq!(plan.rooms.len(), 2);
    assert_eq!(plan.rooms[1].members, vec!["b1", "b2", "c1"]);
    assert_eq!(plan.merged_crews, vec!["charlie"]);
}

#[test]
fn people_without_a_crew_fill_the_smallest_rooms() {
    let people = [
        person("a1", Some("alpha")),
        person("a2", Some("alpha")),
        person("a3", Some("alpha")),
        person("b1", Some("bravo")),
        person("b2", Some("bravo")),
        person("x1", None),
        person("x2", None),
    ];
    let plan = plan_breakouts(&people, BreakoutMode::ByCrew);
    let sizes: Vec<usize> = plan.rooms.iter().map(|r| r.members.len()).collect();
    assert_eq!(sizes, vec![4, 3]);
}

#[test]
fn a_tiny_class_of_lone_members_shares_one_room() {
    let people = [
        person("a1", Some("alpha")),
        person("b1", Some("bravo")),
        person("x1", None),
    ];
    let plan = plan_breakouts(&people, BreakoutMode::ByCrew);
    assert_eq!(plan.rooms.len(), 1);
    assert_eq!(plan.rooms[0].members.len(), 3);
}

#[test]
fn no_room_goes_over_the_media_server_limit() {
    let people: Vec<Present> = (0..30)
        .map(|i| person(&format!("m{i:02}"), Some("big crew")))
        .collect();
    let plan = plan_breakouts(&people, BreakoutMode::ByCrew);
    assert_eq!(plan.rooms.len(), 2);
    for room in &plan.rooms {
        assert!(room.members.len() <= MAX_ROOM_SIZE);
        assert_eq!(room.crew.as_deref(), Some("big crew"));
    }
}

#[test]
fn random_rooms_are_even_and_include_everyone_once() {
    let people: Vec<Present> = (0..17).map(|i| person(&format!("m{i:02}"), None)).collect();
    let plan = plan_breakouts(&people, BreakoutMode::Random { rooms: 4, seed: 7 });
    let mut sizes: Vec<usize> = plan.rooms.iter().map(|r| r.members.len()).collect();
    sizes.sort();
    assert_eq!(sizes, vec![4, 4, 4, 5]);
    let mut everyone: Vec<String> = plan.rooms.into_iter().flat_map(|r| r.members).collect();
    everyone.sort();
    everyone.dedup();
    assert_eq!(everyone.len(), 17);
}

#[test]
fn the_same_seed_gives_the_same_rooms_whatever_the_input_order() {
    let forward: Vec<Present> = (0..12).map(|i| person(&format!("m{i:02}"), None)).collect();
    let mut backward = forward.clone();
    backward.reverse();
    let mode = BreakoutMode::Random { rooms: 3, seed: 42 };
    assert_eq!(
        plan_breakouts(&forward, mode),
        plan_breakouts(&backward, mode)
    );
    // A different seed mixes people differently.
    let other = BreakoutMode::Random { rooms: 3, seed: 43 };
    assert_ne!(
        plan_breakouts(&forward, mode),
        plan_breakouts(&forward, other)
    );
}

#[test]
fn random_never_makes_empty_rooms() {
    let people = [person("a", None), person("b", None)];
    let plan = plan_breakouts(&people, BreakoutMode::Random { rooms: 5, seed: 1 });
    assert_eq!(plan.rooms.len(), 2);
    assert!(plan.rooms.iter().all(|r| !r.members.is_empty()));
}

#[test]
fn nobody_present_means_no_rooms() {
    assert!(plan_breakouts(&[], BreakoutMode::ByCrew).rooms.is_empty());
}

// ---------------------------------------------------------------- credit

#[test]
fn full_attendance_and_answers_suggest_a_pass() {
    let s = suggest(&CreditRule::default(), 60, 60, 6, 6);
    assert_eq!(s.result, Suggested::Pass);
    assert!(s.shortfalls.is_empty());
}

#[test]
fn thresholds_round_up_so_a_pass_always_meets_the_rule() {
    // 80% of 61 minutes is 48.8, so 48 minutes is short and 49 passes.
    let short = suggest(&CreditRule::default(), 61, 48, 0, 0);
    assert_eq!(
        short.shortfalls,
        vec![Shortfall::Presence {
            present_minutes: 48,
            needed_minutes: 49
        }]
    );
    assert_eq!(
        suggest(&CreditRule::default(), 61, 49, 0, 0).result,
        Suggested::Pass
    );
}

#[test]
fn both_reasons_are_listed_when_both_fall_short() {
    let s = suggest(&CreditRule::default(), 60, 30, 5, 1);
    assert_eq!(s.result, Suggested::Short);
    assert_eq!(
        s.shortfalls,
        vec![
            Shortfall::Presence {
                present_minutes: 30,
                needed_minutes: 48
            },
            Shortfall::Activities {
                answered: 1,
                needed: 3
            },
        ]
    );
}

#[test]
fn a_class_with_no_activities_cannot_fail_on_answers() {
    assert_eq!(
        suggest(&CreditRule::default(), 30, 30, 0, 0).result,
        Suggested::Pass
    );
}

#[test]
fn clock_skew_cannot_push_numbers_past_the_class() {
    // Heartbeats said 70 minutes in a 60 minute class; answers can't exceed activities.
    let s = suggest(
        &CreditRule {
            min_present_pct: 100,
            min_answered_pct: 100,
        },
        60,
        70,
        4,
        9,
    );
    assert_eq!(s.result, Suggested::Pass);
}

#[test]
fn shortfalls_serialize_with_a_kind_tag_for_the_sign_off_screen() {
    let s = suggest(&CreditRule::default(), 10, 2, 0, 0);
    let json = serde_json::to_value(&s).unwrap();
    assert_eq!(json["result"], "short");
    assert_eq!(json["shortfalls"][0]["kind"], "presence");
}
