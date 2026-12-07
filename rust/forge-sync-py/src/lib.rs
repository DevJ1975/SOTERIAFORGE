//! Python module `forge_sync`: the server's side of the offline sync rules.
//!
//! `POST /api/sync/batch` (backend/apps/learning/sync.py) asks `plan_batch` what to do
//! with each queued item, then folds the accepted ones into the lesson's state with
//! `merge`, using the same code the app ran on the device.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

/// plan_batch(batch: str) -> str
///
/// `{"items": [...], "seen": [ids], "nowMs": n}` to a JSON array of outcomes
/// (`status` accept / duplicate / reject). Raises ValueError on a malformed batch.
#[pyfunction]
fn plan_batch(py: Python<'_>, batch: &str) -> PyResult<String> {
    py.detach(|| forge_sync::plan_batch_json(batch))
        .map_err(PyValueError::new_err)
}

/// merge(state: str, item: str) -> str
///
/// A lesson's state (JSON, or "null") with one accepted item folded in.
#[pyfunction]
fn merge(state: &str, item: &str) -> PyResult<String> {
    forge_sync::merge_json(state, item).map_err(PyValueError::new_err)
}

#[pymodule(name = "forge_sync")]
fn forge_sync_module(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(plan_batch, m)?)?;
    m.add_function(wrap_pyfunction!(merge, m)?)?;
    m.add("PROTOCOL_VERSION", forge_sync::PROTOCOL_VERSION)?;
    m.add("MAX_BATCH", forge_sync::MAX_BATCH)?;
    Ok(())
}
