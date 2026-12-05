//! Python module `forge_matrix`: the training matrix rules for the Django API.
//!
//! `backend/apps/workforce/rules.py` calls it, and keeps a pure-Python copy of the same
//! rules for servers without the wheel. Dates are `date.toordinal()` integers. A
//! training is passed as a tuple:
//! `(status, enrolled, completed_on, refresher_months, due_on, refresher_due_on, started, cycle)`.

use forge_matrix::{Day, Policy, Route, State, Status, Training};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

type Facts = (
    String,
    bool,
    Option<Day>,
    Option<i64>,
    Option<Day>,
    Option<Day>,
    bool,
    i64,
);

fn training(facts: Facts) -> PyResult<Training> {
    let (
        status,
        enrolled,
        completed_on,
        refresher_months,
        due_on,
        refresher_due_on,
        started,
        cycle,
    ) = facts;
    let status = Status::parse(&status)
        .ok_or_else(|| PyValueError::new_err(format!("unknown training status {status:?}")))?;
    Ok(Training {
        status,
        enrolled,
        completed_on,
        refresher_months,
        due_on,
        refresher_due_on,
        started,
        cycle,
    })
}

fn route(text: &str) -> PyResult<Route> {
    Route::parse(text)
        .ok_or_else(|| PyValueError::new_err(format!("unknown notify route {text:?}")))
}

fn policy(text: &str) -> PyResult<Policy> {
    Policy::parse(text)
        .ok_or_else(|| PyValueError::new_err(format!("unknown supervisor policy {text:?}")))
}

/// add_months(day: int, months: int) -> int
#[pyfunction]
fn add_months(day: Day, months: i64) -> Day {
    forge_matrix::add_months(day, months)
}

/// schedule(starts_on: int, start_offset_days: int, due_within_days: int | None) -> (int, int | None)
#[pyfunction]
#[pyo3(signature = (starts_on, start_offset_days, due_within_days = None))]
fn schedule(
    starts_on: Day,
    start_offset_days: i64,
    due_within_days: Option<i64>,
) -> (Day, Option<Day>) {
    forge_matrix::schedule(starts_on, start_offset_days, due_within_days)
}

/// expires_on(facts) -> int | None
#[pyfunction]
fn expires_on(facts: Facts) -> PyResult<Option<Day>> {
    Ok(training(facts)?.expires_on())
}

/// state(facts, today: int) -> str
#[pyfunction]
fn state(facts: Facts, today: Day) -> PyResult<&'static str> {
    Ok(forge_matrix::state(&training(facts)?, today).as_str())
}

/// states(rows: list[facts], today: int) -> list[str], for a whole matrix at once.
#[pyfunction]
fn states(py: Python<'_>, rows: Vec<Facts>, today: Day) -> PyResult<Vec<&'static str>> {
    let rows = rows
        .into_iter()
        .map(training)
        .collect::<PyResult<Vec<_>>>()?;
    Ok(py.detach(|| {
        rows.iter()
            .map(|t| forge_matrix::state(t, today).as_str())
            .collect()
    }))
}

/// worst(states: list[str]) -> str. Raises ValueError for an unknown or empty list.
#[pyfunction]
fn worst(states: Vec<String>) -> PyResult<&'static str> {
    let parsed = states
        .iter()
        .map(|s| {
            State::parse(s).ok_or_else(|| PyValueError::new_err(format!("unknown state {s:?}")))
        })
        .collect::<PyResult<Vec<_>>>()?;
    forge_matrix::worst(&parsed)
        .map(State::as_str)
        .ok_or_else(|| PyValueError::new_err("worst() of no states"))
}

/// reminder(facts, today: int, remind_days: list[int], refresher_sent: Callable[[str], bool])
///     -> (kind, suffix) | None
///
/// `refresher_sent` is only called when a refresher notice could be due.
#[pyfunction]
fn reminder(
    facts: Facts,
    today: Day,
    remind_days: Vec<i64>,
    refresher_sent: Bound<'_, PyAny>,
) -> PyResult<Option<(String, String)>> {
    let t = training(facts)?;
    let mut error = None;
    let found = forge_matrix::reminder(&t, today, &remind_days, |key| {
        match refresher_sent.call1((key,)).and_then(|v| v.is_truthy()) {
            Ok(sent) => sent,
            Err(e) => {
                error = Some(e);
                true
            }
        }
    });
    match error {
        Some(e) => Err(e),
        None => Ok(found),
    }
}

/// recipients(kind, route, employee_has_email, notify_employee, notify_supervisor) -> (bool, bool)
#[pyfunction]
fn recipients(
    kind: &str,
    notify_route: &str,
    employee_has_email: bool,
    notify_employee: bool,
    notify_supervisor: &str,
) -> PyResult<(bool, bool)> {
    Ok(forge_matrix::recipients(
        kind,
        route(notify_route)?,
        employee_has_email,
        notify_employee,
        policy(notify_supervisor)?,
    ))
}

/// deliveries(kind, route, employee_has_email, notify_employee, notify_supervisor,
///            supervisor_has_email) -> (email employee, email supervisor)
#[pyfunction]
fn deliveries(
    kind: &str,
    notify_route: &str,
    employee_has_email: bool,
    notify_employee: bool,
    notify_supervisor: &str,
    supervisor_has_email: bool,
) -> PyResult<(bool, bool)> {
    Ok(forge_matrix::deliveries(
        kind,
        route(notify_route)?,
        employee_has_email,
        notify_employee,
        policy(notify_supervisor)?,
        supervisor_has_email,
    ))
}

/// route_of(route, employee_has_email) -> str
#[pyfunction]
fn route_of(notify_route: &str, employee_has_email: bool) -> PyResult<&'static str> {
    Ok(route(notify_route)?.resolve(employee_has_email).as_str())
}

#[pymodule(name = "forge_matrix")]
fn forge_matrix_module(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(add_months, m)?)?;
    m.add_function(wrap_pyfunction!(schedule, m)?)?;
    m.add_function(wrap_pyfunction!(expires_on, m)?)?;
    m.add_function(wrap_pyfunction!(state, m)?)?;
    m.add_function(wrap_pyfunction!(states, m)?)?;
    m.add_function(wrap_pyfunction!(worst, m)?)?;
    m.add_function(wrap_pyfunction!(reminder, m)?)?;
    m.add_function(wrap_pyfunction!(recipients, m)?)?;
    m.add_function(wrap_pyfunction!(deliveries, m)?)?;
    m.add_function(wrap_pyfunction!(route_of, m)?)?;
    m.add("DUE_SOON_DAYS", forge_matrix::DUE_SOON_DAYS)?;
    m.add("EXPIRING_DAYS", forge_matrix::EXPIRING_DAYS)?;
    m.add("REOPEN_DAYS", forge_matrix::REOPEN_DAYS)?;
    Ok(())
}
