//! The learner app's copy of the offline sync rules, compiled to WebAssembly.
//!
//! The app's sync queue calls `compact` before sending, `seal` / `open` to keep queued
//! items encrypted on the device, and `retryDelayMs` after a failed send. The server
//! runs the same crate (`forge_sync`) to decide each item.
//!
//! Build: `wasm-pack build rust/forge-sync-wasm --target web` (see rust/README.md).

use wasm_bindgen::prelude::*;

/// The queue with, per lesson, only the earliest completion, the furthest progress and
/// the latest bookmark. Throws on a malformed queue.
#[wasm_bindgen]
pub fn compact(items: &str) -> Result<String, JsError> {
    forge_sync::compact_json(items).map_err(|e| JsError::new(&e))
}

/// What the server would decide for a batch (for tests and diagnostics on the device).
#[wasm_bindgen(js_name = planBatch)]
pub fn plan_batch(batch: &str) -> Result<String, JsError> {
    forge_sync::plan_batch_json(batch).map_err(|e| JsError::new(&e))
}

/// Seal one queued item for a learner: `fs1.` + base64url(nonce ‖ AES-256-GCM).
/// `key` is 32 bytes from the Keychain, `nonce` 12 fresh random bytes.
#[wasm_bindgen]
pub fn seal(key: &[u8], nonce: &[u8], uid: &str, plaintext: &str) -> Result<String, JsError> {
    forge_sync::seal(key, nonce, uid, plaintext.as_bytes())
        .map_err(|e| JsError::new(&e.to_string()))
}

/// Open an item sealed for this learner with this key. Throws if it can't be opened.
#[wasm_bindgen]
pub fn open(key: &[u8], uid: &str, envelope: &str) -> Result<String, JsError> {
    let bytes = forge_sync::open(key, uid, envelope).map_err(|e| JsError::new(&e.to_string()))?;
    String::from_utf8(bytes).map_err(|_| JsError::new("Not UTF-8."))
}

/// Milliseconds to wait before retry number `attempt` (1 = first retry).
#[wasm_bindgen(js_name = retryDelayMs)]
pub fn retry_delay_ms(attempt: u32) -> f64 {
    forge_sync::retry_delay_ms(attempt) as f64
}

/// The queue item format this build reads and writes.
#[wasm_bindgen(js_name = protocolVersion)]
pub fn protocol_version() -> u32 {
    forge_sync::PROTOCOL_VERSION
}
