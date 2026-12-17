//! Live classroom rules for Soteria Forge.
//!
//! Forge's live classroom is split in two on purpose:
//!
//! - **The media server** (self-hosted LiveKit today) only moves audio and video and
//!   enforces the publish rights Forge hands it. It knows nothing about crews, games or
//!   credit.
//! - **Forge** decides everything else: who may talk or share right now, which breakout
//!   room each person sits in, and what a trainer's sign-off should suggest. Those
//!   decisions live here, so the Django API, the iPad/iPhone app and the Android app all
//!   reach the same answer from the same code (the same pattern as `forge-sync`).
//!
//! This crate is pure: nothing here reads a clock, a database or the network. Callers pass
//! in what they know (who is present, minutes, answers) and get a plain answer back.
//!
//! The three areas:
//!
//! - [`policy`]: which media sources a person may publish (mic, camera, screen share),
//!   from the class-wide policy, their role and any per-person override.
//! - [`breakouts`]: filling breakout rooms by crew or at random, merging a crew that has
//!   only one person present, and keeping rooms under the size limit.
//! - [`credit`]: the suggested pass/short result the trainer sees at sign-off. A
//!   suggestion only: the trainer's signature is what creates a training record.
//!
//! See `docs/forge-live-classroom.md` for the product plan these rules serve.

pub mod breakouts;
pub mod credit;
pub mod policy;

pub use breakouts::{plan_breakouts, BreakoutMode, BreakoutPlan, BreakoutRoom, Present};
pub use credit::{suggest, CreditRule, CreditSuggestion, Shortfall, Suggested};
pub use policy::{
    allowed_sources, CameraPolicy, MediaPolicy, MicPolicy, Override, Role, ScreenPolicy, Source,
};

/// The most people the media server lets into one room, trainers included. Matches
/// `MAX_PARTICIPANTS` in `backend/apps/engage/models.py`; raise both together, and only
/// after a real load test proves the bigger number.
pub const MAX_ROOM_SIZE: usize = 21;
