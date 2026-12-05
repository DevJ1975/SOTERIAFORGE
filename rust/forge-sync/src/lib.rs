//! Offline sync rules for the Soteria Forge learner app.
//!
//! When the iPhone / iPad app (or the web app) has no connection, everything a learner
//! does goes into a queue on the device as [`SyncItem`]s. When the connection comes
//! back the app sends the queue to `POST /api/sync/batch`. The app and the server run
//! this same code, so they always agree on:
//!
//! - what a valid item is ([`validate`]);
//! - which items are duplicates (every item has an id made on the device; a resend is
//!   recognised and never counts twice) and what each item's outcome is ([`plan_batch`]);
//! - how two records of the same thing combine ([`merge`]): progress keeps the furthest
//!   point, a completion keeps the first time, "where you left off" keeps the latest;
//! - how the queue shrinks before it is sent ([`compact`]);
//! - when to retry ([`retry_delay_ms`]);
//! - how a queued item is sealed on the device ([`seal`] / [`open`]).
//!
//! Times are milliseconds since the Unix epoch. Nothing here reads a clock or does I/O:
//! the caller passes `now_ms`.

mod envelope;
mod rules;

pub use envelope::{open, seal, EnvelopeError, ENVELOPE_PREFIX};
pub use rules::*;

/// Wire format of a queue item. Bumped on any change the other side must know about.
pub const PROTOCOL_VERSION: u32 = 1;
