//! Jay's training matrix rules, as the daily job applies them.

use forge_matrix::*;

fn d(y: i64, m: u32, day: u32) -> Day {
    from_civil(y, m, day)
}

fn active(due: Option<Day>) -> Training {
    Training {
        status: Status::Active,
        enrolled: true,
        completed_on: None,
        refresher_months: None,
        due_on: due,
        refresher_due_on: None,
        started: false,
        cycle: 1,
    }
}

const REMIND: [i64; 2] = [7, 1];

fn never_sent(_: &str) -> bool {
    false
}

#[test]
fn add_months_clamps_to_month_end() {
    assert_eq!(add_months(d(2026, 1, 31), 1), d(2026, 2, 28));
    assert_eq!(add_months(d(2028, 1, 31), 1), d(2028, 2, 29));
    assert_eq!(add_months(d(2026, 12, 15), 12), d(2027, 12, 15));
    assert_eq!(add_months(d(2026, 11, 30), 3), d(2027, 2, 28));
    assert_eq!(add_months(d(2026, 5, 5), 0), d(2026, 5, 5));
}

#[test]
fn schedule_unlocks_after_the_offset_and_is_due_after_that() {
    let start = d(2027, 1, 4);
    assert_eq!(schedule(start, 0, Some(14)), (start, Some(d(2027, 1, 18))));
    assert_eq!(schedule(start, 30, None), (d(2027, 2, 3), None));
    assert_eq!(schedule(start, 0, Some(0)), (start, None));
}

#[test]
fn states_through_the_life_of_a_training() {
    let today = d(2027, 3, 1);
    let mut t = active(Some(d(2027, 3, 20)));
    assert_eq!(state(&t, today), State::NotStarted);
    t.started = true;
    assert_eq!(state(&t, today), State::InProgress);
    assert_eq!(state(&t, d(2027, 3, 13)), State::DueSoon);
    assert_eq!(state(&t, d(2027, 3, 20)), State::DueSoon);
    assert_eq!(state(&t, d(2027, 3, 21)), State::Overdue);

    t.completed_on = Some(d(2027, 3, 10));
    assert_eq!(state(&t, d(2027, 4, 1)), State::Completed);
    t.refresher_months = Some(12);
    assert_eq!(t.expires_on(), Some(d(2028, 3, 10)));
    assert_eq!(state(&t, d(2028, 2, 8)), State::Completed);
    assert_eq!(state(&t, d(2028, 2, 9)), State::Expiring);
    assert_eq!(state(&t, d(2028, 3, 10)), State::Expired);

    t.status = Status::NotRequired;
    assert_eq!(state(&t, today), State::NotRequired);
    let scheduled = Training {
        status: Status::Scheduled,
        ..active(None)
    };
    assert_eq!(state(&scheduled, today), State::Scheduled);
    let unenrolled = Training {
        enrolled: false,
        ..active(None)
    };
    assert_eq!(state(&unenrolled, today), State::Scheduled);
}

#[test]
fn worst_state_wins_a_cell() {
    assert_eq!(
        worst(&[State::Completed, State::DueSoon, State::Expiring]),
        Some(State::DueSoon)
    );
    assert_eq!(
        worst(&[State::Expired, State::Overdue]),
        Some(State::Overdue)
    );
    assert_eq!(worst(&[]), None);
}

#[test]
fn employee_reminders_at_seven_days_one_day_and_overdue() {
    let due = d(2027, 3, 20);
    let t = active(Some(due));
    let at = |day| reminder(&t, day, &REMIND, never_sent);
    assert_eq!(at(d(2027, 3, 12)), None);
    assert_eq!(
        at(d(2027, 3, 13)),
        Some(("due_7".into(), "2027-03-20".into()))
    );
    assert_eq!(
        at(d(2027, 3, 18)),
        Some(("due_7".into(), "2027-03-20".into()))
    );
    assert_eq!(
        at(d(2027, 3, 19)),
        Some(("due_1".into(), "2027-03-20".into()))
    );
    assert_eq!(
        at(d(2027, 3, 20)),
        Some(("due_1".into(), "2027-03-20".into()))
    );
    // Overdue, then once a week.
    assert_eq!(
        at(d(2027, 3, 21)),
        Some(("overdue".into(), "2027-03-20:w0".into()))
    );
    assert_eq!(
        at(d(2027, 3, 26)),
        Some(("overdue".into(), "2027-03-20:w0".into()))
    );
    assert_eq!(
        at(d(2027, 3, 27)),
        Some(("overdue".into(), "2027-03-20:w1".into()))
    );
    // No due date: nothing until it's finished.
    assert_eq!(
        reminder(&active(None), d(2027, 3, 21), &REMIND, never_sent),
        None
    );
}

#[test]
fn refresher_retake_is_announced_once_then_due_reminders_follow() {
    let mut t = active(Some(d(2026, 1, 10)));
    t.refresher_due_on = Some(d(2027, 3, 20));
    t.cycle = 2;
    let today = d(2027, 2, 20);
    let mut asked = vec![];
    let first = reminder(&t, today, &REMIND, |k| {
        asked.push(k.to_string());
        false
    });
    assert_eq!(first, Some(("refresher".into(), "2027-03-20:c2".into())));
    assert_eq!(asked, ["2027-03-20:c2"]);
    // Already sent: the retake's own due date drives the reminders.
    assert_eq!(reminder(&t, today, &REMIND, |_| true), None);
    assert_eq!(
        reminder(&t, d(2027, 3, 13), &REMIND, |_| true),
        Some(("due_7".into(), "2027-03-20".into()))
    );
}

#[test]
fn certification_expiry_notices() {
    let mut t = active(None);
    t.completed_on = Some(d(2026, 3, 10));
    t.refresher_months = Some(12);
    assert_eq!(
        reminder(&t, d(2027, 2, 20), &REMIND, never_sent),
        Some(("expiring".into(), "2027-03-10".into()))
    );
    assert_eq!(
        reminder(&t, d(2027, 3, 10), &REMIND, never_sent),
        Some(("expired".into(), "2027-03-10".into()))
    );
    // Finished and not near expiry: nothing, and the refresher lookup isn't asked.
    let quiet = reminder(&t, d(2026, 6, 1), &REMIND, |_| panic!("not asked"));
    assert_eq!(quiet, None);
}

#[test]
fn supervisor_copied_once_overdue() {
    let p = Policy::Overdue;
    assert_eq!(
        recipients("due_7", Route::Auto, true, true, p),
        (true, false)
    );
    assert_eq!(
        recipients("overdue", Route::Auto, true, true, p),
        (true, true)
    );
    assert_eq!(
        recipients("expired", Route::Auto, true, true, p),
        (true, true)
    );
    assert_eq!(
        recipients("expiring", Route::Auto, true, true, p),
        (true, false)
    );
    assert_eq!(
        recipients("due_7", Route::Auto, true, true, Policy::Always),
        (true, true)
    );
    assert_eq!(
        recipients("overdue", Route::Auto, true, true, Policy::Never),
        (true, false)
    );
    assert_eq!(
        recipients("due_7", Route::Auto, true, false, p),
        (false, false)
    );
}

#[test]
fn staff_without_email_go_to_the_supervisor() {
    let p = Policy::Overdue;
    // `auto` with no email: every notice to the supervisor.
    assert_eq!(
        recipients("due_7", Route::Auto, false, true, p),
        (false, true)
    );
    assert_eq!(
        recipients("due_7", Route::Supervisor, true, true, p),
        (false, true)
    );
    assert_eq!(
        recipients("due_7", Route::Both, true, true, p),
        (true, true)
    );
    // `employee` for someone without an email: the supervisor stands in rather than
    // nobody hearing about it until it is overdue.
    assert_eq!(
        recipients("due_7", Route::Employee, false, true, p),
        (false, true)
    );
    assert_eq!(Route::Employee.resolve(false), Route::Supervisor);
    assert_eq!(Route::Employee.resolve(true), Route::Employee);
    // No supervisor with an email: an employee routed to them is told directly.
    assert_eq!(
        deliveries("due_7", Route::Supervisor, true, true, p, false),
        (true, false)
    );
    assert_eq!(
        deliveries("due_7", Route::Auto, false, true, p, false),
        (false, false)
    );
    assert_eq!(
        deliveries("overdue", Route::Auto, true, true, p, false),
        (true, false)
    );
    assert_eq!(
        deliveries("overdue", Route::Auto, true, true, p, true),
        (true, true)
    );
}
