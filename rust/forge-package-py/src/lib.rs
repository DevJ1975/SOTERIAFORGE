//! Python module `forge_package`: safe SCORM package import for Django.
//!
//! `backend/apps/standards/packages.py` calls `extract` from the import worker
//! (`manage.py process_scorm`) and `inspect` where a package is checked in memory.
//! Both release the GIL while they inflate and parse.

use std::path::PathBuf;
use std::time::Duration;

use forge_package::{Metadata, PackageError, DEFAULT_TIME_LIMIT};
use pyo3::create_exception;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyDict, PyList, PyTuple};

create_exception!(
    forge_package,
    Rejected,
    PyValueError,
    "The package is refused: args are (code, message); the message is safe to show."
);

fn rejected(error: PackageError) -> PyErr {
    Rejected::new_err((error.code(), error.to_string()))
}

fn limit(seconds: Option<f64>) -> PyResult<Duration> {
    match seconds {
        None => Ok(DEFAULT_TIME_LIMIT),
        Some(s) => Duration::try_from_secs_f64(s)
            .map_err(|_| PyValueError::new_err("timeout_seconds must be a non-negative number")),
    }
}

fn metadata<'py>(py: Python<'py>, m: &Metadata) -> PyResult<Bound<'py, PyDict>> {
    let d = PyDict::new(py);
    d.set_item("version", m.version.as_str())?;
    d.set_item("launch", &m.launch)?;
    d.set_item("title", &m.title)?;
    let files = PyDict::new(py);
    for (name, size) in &m.files {
        files.set_item(name, size)?;
    }
    d.set_item("files", files)?;
    d.set_item("sha256", &m.sha256)?;
    Ok(d)
}

/// inspect(data: bytes, timeout_seconds: float | None = None) -> (dict, list[tuple[str, bytes]])
///
/// Check a package; return its metadata {"version", "launch", "title", "files"
/// (name -> size), "sha256"} and every file's bytes. Raises Rejected(code, message).
#[pyfunction]
#[pyo3(signature = (data, timeout_seconds=None))]
fn inspect<'py>(
    py: Python<'py>,
    data: &[u8],
    timeout_seconds: Option<f64>,
) -> PyResult<Bound<'py, PyTuple>> {
    let limit = limit(timeout_seconds)?;
    let package = py
        .detach(|| forge_package::inspect(data, limit))
        .map_err(rejected)?;
    let contents = PyList::empty(py);
    for (name, body) in &package.contents {
        contents.append((name, PyBytes::new(py, body)))?;
    }
    PyTuple::new(
        py,
        [
            metadata(py, &package.metadata)?.into_any(),
            contents.into_any(),
        ],
    )
}

/// extract(data: bytes, directory: str, timeout_seconds: float | None = None) -> dict
///
/// Check a package and write its files under `directory` (existing, new, empty).
/// Returns the metadata as `inspect` does. Raises Rejected(code, message).
#[pyfunction]
#[pyo3(signature = (data, directory, timeout_seconds=None))]
fn extract<'py>(
    py: Python<'py>,
    data: &[u8],
    directory: PathBuf,
    timeout_seconds: Option<f64>,
) -> PyResult<Bound<'py, PyDict>> {
    let limit = limit(timeout_seconds)?;
    let m = py
        .detach(|| forge_package::extract_to(data, &directory, limit))
        .map_err(rejected)?;
    metadata(py, &m)
}

/// safe_path(value: str) -> str
///
/// `value` if it is a safe relative path inside a package; raises Rejected.
#[pyfunction]
fn safe_path(value: &str) -> PyResult<&str> {
    forge_package::safe_path(value).map_err(rejected)
}

#[pymodule(name = "forge_package")]
fn forge_package_module(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("Rejected", m.py().get_type::<Rejected>())?;
    m.add_function(wrap_pyfunction!(inspect, m)?)?;
    m.add_function(wrap_pyfunction!(extract, m)?)?;
    m.add_function(wrap_pyfunction!(safe_path, m)?)?;
    m.add("MAX_ZIP", forge_package::MAX_ZIP)?;
    m.add("MAX_EXPANDED", forge_package::MAX_EXPANDED)?;
    m.add("MAX_FILE", forge_package::MAX_FILE)?;
    m.add("MAX_FILES", forge_package::MAX_FILES)?;
    Ok(())
}
