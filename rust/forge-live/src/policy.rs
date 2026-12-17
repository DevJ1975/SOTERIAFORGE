//! Who may publish what in a live class.
//!
//! The trainer sets one class-wide [`MediaPolicy`] ("mics open", "hands only", "mics
//! off", and so on) and can override it for one person ("let Maria share her screen").
//! [`allowed_sources`] turns that into the exact list of sources the media server should
//! allow for one person. Forge sends that list to the media server whenever it changes,
//! so "mute all" really takes away the right to unmute rather than muting once and
//! hoping nobody unmutes again (the weakness of the old `media.mute`).

use serde::{Deserialize, Serialize};

/// A media source the media server can allow or block. Names match LiveKit's
/// `TrackSource` so the Django side can pass them straight through.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Source {
    Camera,
    Microphone,
    ScreenShare,
    ScreenShareAudio,
}

/// Where a person stands in this class. Decided by Forge from their account and any
/// per-class grant (a co-host is another instructor the host promoted for this class).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Role {
    Host,
    Cohost,
    /// A company admin watching the class. Never publishes; learners see a badge.
    Observer,
    Learner,
}

/// Class-wide microphone rule.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MicPolicy {
    /// Anyone may unmute.
    #[default]
    Open,
    /// Only someone the trainer has called on (from the hand queue) may unmute.
    HandsOnly,
    /// Nobody but trainers.
    Off,
}

/// Class-wide camera rule. Forge never turns a camera on for someone; it can only allow
/// or block it.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CameraPolicy {
    #[default]
    Allowed,
    Off,
}

/// Class-wide screen-share rule.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ScreenPolicy {
    /// Trainers only (today's behaviour).
    #[default]
    TrainersOnly,
    /// Learners may share too. Rare: used for a learner presenting a report-back.
    Everyone,
}

/// The trainer's class-wide settings.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Serialize, Deserialize)]
pub struct MediaPolicy {
    #[serde(default)]
    pub mic: MicPolicy,
    #[serde(default)]
    pub camera: CameraPolicy,
    #[serde(default)]
    pub screen: ScreenPolicy,
}

/// A per-person exception the trainer set. `None` means "follow the class policy";
/// `Some(true)` allows, `Some(false)` blocks, whatever the class policy says.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Serialize, Deserialize)]
pub struct Override {
    #[serde(default)]
    pub mic: Option<bool>,
    #[serde(default)]
    pub camera: Option<bool>,
    #[serde(default)]
    pub screen: Option<bool>,
}

/// The sources this person may publish right now, sorted and without repeats.
///
/// `called_on` is true while the trainer has this person "on the floor" from the hand
/// queue: under [`MicPolicy::HandsOnly`] that is what lets them speak.
///
/// Rules, in order:
/// 1. Hosts and co-hosts may always publish everything. A trainer must never be able
///    to lock themselves out.
/// 2. Observers never publish. If the trainer wants them to speak, the trainer changes
///    their role, which is visible to the class.
/// 3. Learners follow the class policy, then any per-person override wins.
///    Screen-share audio always travels with screen share.
pub fn allowed_sources(
    policy: &MediaPolicy,
    role: Role,
    person: &Override,
    called_on: bool,
) -> Vec<Source> {
    let (mic, camera, screen) = match role {
        Role::Host | Role::Cohost => (true, true, true),
        Role::Observer => (false, false, false),
        Role::Learner => {
            let class_mic = match policy.mic {
                MicPolicy::Open => true,
                MicPolicy::HandsOnly => called_on,
                MicPolicy::Off => false,
            };
            let class_camera = policy.camera == CameraPolicy::Allowed;
            let class_screen = policy.screen == ScreenPolicy::Everyone;
            (
                person.mic.unwrap_or(class_mic),
                person.camera.unwrap_or(class_camera),
                person.screen.unwrap_or(class_screen),
            )
        }
    };

    let mut sources = Vec::new();
    if camera {
        sources.push(Source::Camera);
    }
    if mic {
        sources.push(Source::Microphone);
    }
    if screen {
        sources.push(Source::ScreenShare);
        sources.push(Source::ScreenShareAudio);
    }
    sources.sort();
    sources
}
