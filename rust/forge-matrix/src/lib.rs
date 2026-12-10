//! Training matrix rules for Soteria Forge.
//!
//! The decisions the daily `run_training_matrix` job and the matrix screens make for
//! one employee's required training: when it unlocks and is due, what state it is in,
//! when a certification expires, which reminder (if any) is due today, and who gets it.
//!
//! Django stays the source of truth: it loads the rows (under the tenant's row-level
//! security), asks these functions what to do, and writes the results. Nothing here
//! touches a database, the clock or the network, so the same answers come out of the
//! server, a test, or (later) the mobile app.
//!
//! Dates are proleptic Gregorian ordinals, the same numbers as Python's
//! `date.toordinal()` (0001-01-01 is 1), so no date library is needed on either side.

use std::fmt;

/// A calendar day as a proleptic Gregorian ordinal (Python's `date.toordinal()`).
pub type Day = i64;

/// Days before the due date that count as "due soon".
pub const DUE_SOON_DAYS: i64 = 7;
/// Days before a certification expires that count as "expiring".
pub const EXPIRING_DAYS: i64 = 30;
/// A certification's course reopens this many days before it expires (the refresher).
pub const REOPEN_DAYS: i64 = EXPIRING_DAYS;

// Python's ordinal of 1970-01-01; the civil conversions below count from it.
const UNIX_EPOCH_ORDINAL: i64 = 719_163;

/// (year, month 1-12, day 1-31) of an ordinal.
pub fn to_civil(day: Day) -> (i64, u32, u32) {
    // Howard Hinnant's civil_from_days.
    let z = day - UNIX_EPOCH_ORDINAL + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z.rem_euclid(146_097);
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = (doy - (153 * mp + 2) / 5 + 1) as u32;
    let m = if mp < 10 { mp + 3 } else { mp - 9 } as u32;
    let y = yoe + era * 400 + i64::from(m <= 2);
    (y, m, d)
}

/// The ordinal of a calendar date (month 1-12, day 1-31; not range-checked).
pub fn from_civil(year: i64, month: u32, day: u32) -> Day {
    // Howard Hinnant's days_from_civil.
    let y = if month <= 2 { year - 1 } else { year };
    let era = y.div_euclid(400);
    let yoe = y.rem_euclid(400);
    let m = i64::from(month);
    let mp = if m > 2 { m - 3 } else { m + 9 };
    let doy = (153 * mp + 2) / 5 + i64::from(day) - 1;
    let doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    era * 146_097 + doe - 719_468 + UNIX_EPOCH_ORDINAL
}

fn is_leap(year: i64) -> bool {
    year % 4 == 0 && (year % 100 != 0 || year % 400 == 0)
}

fn days_in_month(year: i64, month: u32) -> u32 {
    match month {
        2 if is_leap(year) => 29,
        2 => 28,
        4 | 6 | 9 | 11 => 30,
        _ => 31,
    }
}

/// `YYYY-MM-DD`, as Python's `str(date)` writes it (these strings are reminder keys).
pub fn iso(day: Day) -> String {
    let (y, m, d) = to_civil(day);
    format!("{y:04}-{m:02}-{d:02}")
}

/// The same day `months` later, clamped to the end of a shorter month (Jan 31 + 1 = Feb 28).
pub fn add_months(day: Day, months: i64) -> Day {
    let (y, m, d) = to_civil(day);
    let month = i64::from(m) - 1 + months;
    let year = y + month.div_euclid(12);
    let month = (month.rem_euclid(12) + 1) as u32;
    from_civil(year, month, d.min(days_in_month(year, month)))
}

/// (unlocks on, due on) for a requirement of a position that starts on `starts_on`.
/// No `due_within_days` (or 0) means no due date.
pub fn schedule(
    starts_on: Day,
    start_offset_days: i64,
    due_within_days: Option<i64>,
) -> (Day, Option<Day>) {
    let available = starts_on + start_offset_days;
    let due = match due_within_days {
        Some(days) if days != 0 => Some(available + days),
        _ => None,
    };
    (available, due)
}

/// `TrainingAssignment.status`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Status {
    Scheduled,
    Active,
    NotRequired,
}

impl Status {
    pub fn parse(text: &str) -> Option<Status> {
        match text {
            "scheduled" => Some(Status::Scheduled),
            "active" => Some(Status::Active),
            "not_required" => Some(Status::NotRequired),
            _ => None,
        }
    }
}

/// What the rules need to know about one required training (a `TrainingAssignment`
/// and its enrollment).
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Training {
    pub status: Status,
    /// An enrollment exists.
    pub enrolled: bool,
    /// The day (in the tenant's time zone) the enrollment was completed, if it was.
    pub completed_on: Option<Day>,
    pub refresher_months: Option<i64>,
    pub due_on: Option<Day>,
    /// Set while a refresher retake is open; takes over from `due_on`.
    pub refresher_due_on: Option<Day>,
    /// The enrollment has progress (`progress_pct > 0`).
    pub started: bool,
    /// The enrollment's retake cycle.
    pub cycle: i64,
}

impl Training {
    pub fn effective_due_on(&self) -> Option<Day> {
        self.refresher_due_on.or(self.due_on)
    }

    /// When the certification expires: completion plus the refresher period.
    pub fn expires_on(&self) -> Option<Day> {
        if !self.enrolled {
            return None;
        }
        expires_on(self.completed_on, self.refresher_months)
    }
}

/// Completion day plus `refresher_months`; none without both (0 months means none).
pub fn expires_on(completed_on: Option<Day>, refresher_months: Option<i64>) -> Option<Day> {
    match (completed_on, refresher_months) {
        (Some(done), Some(months)) if months != 0 => Some(add_months(done, months)),
        _ => None,
    }
}

/// Where a training stands today, as shown in the matrix.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum State {
    // Declared worst first: a cell covering several requirements shows the most urgent.
    Overdue,
    Expired,
    DueSoon,
    Expiring,
    NotStarted,
    InProgress,
    Scheduled,
    Completed,
    NotRequired,
}

impl State {
    pub const ALL: [State; 9] = [
        State::Overdue,
        State::Expired,
        State::DueSoon,
        State::Expiring,
        State::NotStarted,
        State::InProgress,
        State::Scheduled,
        State::Completed,
        State::NotRequired,
    ];

    pub fn as_str(self) -> &'static str {
        match self {
            State::Overdue => "overdue",
            State::Expired => "expired",
            State::DueSoon => "due_soon",
            State::Expiring => "expiring",
            State::NotStarted => "not_started",
            State::InProgress => "in_progress",
            State::Scheduled => "scheduled",
            State::Completed => "completed",
            State::NotRequired => "not_required",
        }
    }

    pub fn parse(text: &str) -> Option<State> {
        State::ALL.into_iter().find(|s| s.as_str() == text)
    }

    fn open(self) -> bool {
        matches!(self, State::NotStarted | State::InProgress | State::DueSoon)
    }
}

impl fmt::Display for State {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.as_str())
    }
}

pub fn state(t: &Training, today: Day) -> State {
    if t.status == Status::NotRequired {
        return State::NotRequired;
    }
    if t.status == Status::Scheduled || !t.enrolled {
        return State::Scheduled;
    }
    if t.completed_on.is_some() {
        return match t.expires_on() {
            None => State::Completed,
            Some(expiry) if expiry <= today => State::Expired,
            Some(expiry) if expiry - today <= EXPIRING_DAYS => State::Expiring,
            Some(_) => State::Completed,
        };
    }
    if let Some(due) = t.effective_due_on() {
        if due < today {
            return State::Overdue;
        }
        if due - today <= DUE_SOON_DAYS {
            return State::DueSoon;
        }
    }
    if t.started {
        State::InProgress
    } else {
        State::NotStarted
    }
}

/// The most urgent of several states; none for an empty list.
pub fn worst(states: &[State]) -> Option<State> {
    states.iter().copied().min()
}

/// The reminder due today for one training: (kind, dedupe suffix).
///
/// Kinds: `overdue` (re-sent weekly), `expired`, `expiring`, `refresher` (once per
/// retake), and `due_<n>` for the tightest of `remind_days` the due date is inside, so a
/// missed run still catches up once. `refresher_sent(suffix)` says whether the refresher
/// notice with that suffix already went out; it is only asked when it matters.
pub fn reminder(
    t: &Training,
    today: Day,
    remind_days: &[i64],
    mut refresher_sent: impl FnMut(&str) -> bool,
) -> Option<(String, String)> {
    let s = state(t, today);
    match s {
        State::Overdue => {
            let due = t.effective_due_on()?;
            let weeks = (today - due).div_euclid(7);
            return Some(("overdue".into(), format!("{}:w{weeks}", iso(due))));
        }
        State::Expired => return Some(("expired".into(), iso(t.expires_on()?))),
        State::Expiring => return Some(("expiring".into(), iso(t.expires_on()?))),
        _ => {}
    }
    if !s.open() {
        return None;
    }
    if let Some(refresher_due) = t.refresher_due_on {
        let key = format!("{}:c{}", iso(refresher_due), t.cycle);
        if !refresher_sent(&key) {
            return Some(("refresher".into(), key));
        }
    }
    let due = t.effective_due_on()?;
    let left = due - today;
    let window = remind_days.iter().copied().filter(|&d| left <= d).min()?;
    Some((format!("due_{window}"), iso(due)))
}

/// `EmployeeProfile.notify_route`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Route {
    Auto,
    Employee,
    Supervisor,
    Both,
}

impl Route {
    pub fn parse(text: &str) -> Option<Route> {
        match text {
            "auto" => Some(Route::Auto),
            "employee" => Some(Route::Employee),
            "supervisor" => Some(Route::Supervisor),
            "both" => Some(Route::Both),
            _ => None,
        }
    }

    pub fn as_str(self) -> &'static str {
        match self {
            Route::Auto => "auto",
            Route::Employee => "employee",
            Route::Supervisor => "supervisor",
            Route::Both => "both",
        }
    }

    /// `auto` becomes `employee` for staff with an email, else `supervisor`. `employee`
    /// for someone without an email also becomes `supervisor`: there is nobody else to
    /// tell, and a silent notice is worse than one to the supervisor.
    pub fn resolve(self, employee_has_email: bool) -> Route {
        match self {
            Route::Auto | Route::Employee if employee_has_email => Route::Employee,
            Route::Auto | Route::Employee => Route::Supervisor,
            other => other,
        }
    }
}

/// `MatrixSettings.notify_supervisor`: when the supervisor is copied.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Policy {
    Always,
    Overdue,
    Never,
}

impl Policy {
    pub fn parse(text: &str) -> Option<Policy> {
        match text {
            "always" => Some(Policy::Always),
            "overdue" => Some(Policy::Overdue),
            "never" => Some(Policy::Never),
            _ => None,
        }
    }
}

/// (email the employee, email the supervisor) for one notice, by the tenant's rules.
pub fn recipients(
    kind: &str,
    route: Route,
    employee_has_email: bool,
    notify_employee: bool,
    notify_supervisor: Policy,
) -> (bool, bool) {
    let route = route.resolve(employee_has_email);
    let to_employee =
        matches!(route, Route::Employee | Route::Both) && employee_has_email && notify_employee;
    let to_supervisor = match route {
        // The supervisor stands in for the employee: every notice.
        Route::Supervisor | Route::Both => true,
        _ => match notify_supervisor {
            Policy::Always => true,
            Policy::Overdue => matches!(kind, "overdue" | "expired"),
            Policy::Never => false,
        },
    };
    (to_employee, to_supervisor)
}

/// Who actually gets this notice: `recipients`, then two facts about the supervisor.
/// With no supervisor who has an email, nobody is copied, and an employee whose notices
/// were routed to that supervisor is told directly when they have an email.
pub fn deliveries(
    kind: &str,
    route: Route,
    employee_has_email: bool,
    notify_employee: bool,
    notify_supervisor: Policy,
    supervisor_has_email: bool,
) -> (bool, bool) {
    let (mut to_employee, to_supervisor) = recipients(
        kind,
        route,
        employee_has_email,
        notify_employee,
        notify_supervisor,
    );
    if !supervisor_has_email
        && route.resolve(employee_has_email) == Route::Supervisor
        && employee_has_email
    {
        to_employee = true;
    }
    (to_employee, to_supervisor && supervisor_has_email)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn d(y: i64, m: u32, day: u32) -> Day {
        from_civil(y, m, day)
    }

    #[test]
    fn ordinals_match_python() {
        // date(1970, 1, 1).toordinal(), date(2026, 12, 5).toordinal(), date(1, 1, 1)
        assert_eq!(d(1970, 1, 1), 719_163);
        assert_eq!(d(2026, 12, 5), 739_955);
        assert_eq!(d(1, 1, 1), 1);
        for day in [1, 59, 60, 61, 719_163, 739_955, 3_652_059] {
            let (y, m, dd) = to_civil(day);
            assert_eq!(from_civil(y, m, dd), day);
        }
        assert_eq!(iso(d(2027, 3, 9)), "2027-03-09");
    }
}
