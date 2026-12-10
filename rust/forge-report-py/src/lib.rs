//! Python module `forge_report`: renders the client report and completion certificates
//! for Django (`backend/apps/reports/render.py`). The GIL is released while rendering.

use pyo3::create_exception;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;

create_exception!(
    forge_report,
    RenderError,
    PyValueError,
    "The spec or the logo couldn't be used. The message is for logs, not for users."
);

type Render = fn(&str, Option<&[u8]>) -> Result<Vec<u8>, forge_report::Error>;

fn run(py: Python<'_>, render: Render, spec: &str, logo: Option<&[u8]>) -> PyResult<Py<PyBytes>> {
    let bytes = py
        .detach(|| render(spec, logo))
        .map_err(|e| RenderError::new_err(e.to_string()))?;
    Ok(PyBytes::new(py, &bytes).unbind())
}

/// report_pdf(spec: str, logo: bytes | None = None) -> bytes
#[pyfunction]
#[pyo3(signature = (spec, logo = None))]
fn report_pdf(py: Python<'_>, spec: &str, logo: Option<&[u8]>) -> PyResult<Py<PyBytes>> {
    run(py, forge_report::report_pdf, spec, logo)
}

/// report_pptx(spec: str, logo: bytes | None = None) -> bytes
#[pyfunction]
#[pyo3(signature = (spec, logo = None))]
fn report_pptx(py: Python<'_>, spec: &str, logo: Option<&[u8]>) -> PyResult<Py<PyBytes>> {
    run(py, forge_report::report_pptx, spec, logo)
}

/// certificates_pdf(spec: str, logo: bytes | None = None) -> bytes
#[pyfunction]
#[pyo3(signature = (spec, logo = None))]
fn certificates_pdf(py: Python<'_>, spec: &str, logo: Option<&[u8]>) -> PyResult<Py<PyBytes>> {
    run(py, forge_report::certificates_pdf, spec, logo)
}

#[pymodule(name = "forge_report")]
fn forge_report_module(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(report_pdf, m)?)?;
    m.add_function(wrap_pyfunction!(report_pptx, m)?)?;
    m.add_function(wrap_pyfunction!(certificates_pdf, m)?)?;
    m.add("SPEC_VERSION", forge_report::SPEC_VERSION)?;
    m.add("CERTIFICATE_SPEC", forge_report::CERTIFICATE_SPEC)?;
    m.add("RenderError", m.py().get_type::<RenderError>())?;
    Ok(())
}
