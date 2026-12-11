"""Training matrix rules: schedule, status, certification expiry, reminders, recipients.

The decisions only; `services` and `notify` load the rows and act on the answers, so
Django stays the source of truth and tenant isolation (RLS) is untouched.

Two engines give the same answers:

- `rust`: the `forge_matrix` module built from `rust/forge-matrix` (see rust/README.md),
  shared with anything else that needs the rules.
- `python`: the reference copy below, used when the wheel isn't installed.

`FORGE_MATRIX_ENGINE` picks one: `auto` (default: Rust when installed), `rust` (fail
loudly without the wheel) or `python`. tests/test_matrix_rules.py holds both engines to
the same answers.
"""

import calendar
from datetime import date, timedelta

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone

try:
    import forge_matrix
except ImportError:  # the wheel isn't built into this environment
    forge_matrix = None

DUE_SOON_DAYS = 7
EXPIRING_DAYS = 30
# A certification's course reopens this many days before it expires (the refresher).
REOPEN_DAYS = EXPIRING_DAYS

# `TrainingAssignment.Status`, `NoticeRoute` and `NotifyPolicy` values (kept as plain
# strings so this module doesn't import the models).
_SCHEDULED, _NOT_REQUIRED = "scheduled", "not_required"
_AUTO, _EMPLOYEE, _SUPERVISOR, _BOTH = "auto", "employee", "supervisor", "both"


class State:
    NOT_REQUIRED = "not_required"
    SCHEDULED = "scheduled"
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    DUE_SOON = "due_soon"
    OVERDUE = "overdue"
    COMPLETED = "completed"
    EXPIRING = "expiring"
    EXPIRED = "expired"


# Worst first: a cell covering several requirements shows the most urgent one.
SEVERITY = [
    State.OVERDUE,
    State.EXPIRED,
    State.DUE_SOON,
    State.EXPIRING,
    State.NOT_STARTED,
    State.IN_PROGRESS,
    State.SCHEDULED,
    State.COMPLETED,
    State.NOT_REQUIRED,
]


def engine() -> str:
    """The engine in use: "rust" or "python"."""
    wanted = getattr(settings, "FORGE_MATRIX_ENGINE", "auto")
    if wanted == "python":
        return "python"
    if wanted == "rust":
        if forge_matrix is None:
            raise ImproperlyConfigured("FORGE_MATRIX_ENGINE=rust but forge_matrix isn't installed")
        return "rust"
    if wanted != "auto":
        raise ImproperlyConfigured(f"FORGE_MATRIX_ENGINE must be auto, rust or python: {wanted!r}")
    return "rust" if forge_matrix is not None else "python"


def _rust():
    return forge_matrix if engine() == "rust" else None


# ---------------------------------------------------------------- facts

# What the rules need to know about one TrainingAssignment and its enrollment. Dates are
# `date.toordinal()` integers, which is how `forge_matrix` takes them:
# (status, enrolled, completed_on, refresher_months, due_on, refresher_due_on, started, cycle)
Facts = tuple[str, bool, int | None, int | None, int | None, int | None, bool, int]


def _ord(day: date | None) -> int | None:
    return day.toordinal() if day is not None else None


def _day(ordinal: int | None) -> date | None:
    return date.fromordinal(ordinal) if ordinal is not None else None


def facts(training) -> Facts:
    e = training.enrollment
    completed_on = (
        timezone.localtime(e.completed_at).date().toordinal()
        if e is not None and e.completed_at is not None
        else None
    )
    return (
        str(training.status),
        e is not None,
        completed_on,
        training.refresher_months,
        _ord(training.due_on),
        _ord(training.refresher_due_on),
        e is not None and e.progress_pct > 0,
        e.cycle if e is not None else 0,
    )


# ---------------------------------------------------------------- reference (Python)


def py_add_months(day: date, months: int) -> date:
    month = day.month - 1 + months
    year = day.year + month // 12
    month = month % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def py_schedule(
    starts_on: date, start_offset_days: int, due_within_days: int | None
) -> tuple[date, date | None]:
    available = starts_on + timedelta(days=start_offset_days)
    due = available + timedelta(days=due_within_days) if due_within_days else None
    return available, due


def py_expires_on(f: Facts) -> date | None:
    _status, enrolled, completed_on, months, *_ = f
    if not enrolled or completed_on is None or not months:
        return None
    return py_add_months(date.fromordinal(completed_on), months)


def _effective_due(f: Facts) -> date | None:
    return _day(f[5] if f[5] is not None else f[4])


def py_state(f: Facts, today: date) -> str:
    status, enrolled, completed_on, _months, _due, _refresher_due, started, _cycle = f
    if status == _NOT_REQUIRED:
        return State.NOT_REQUIRED
    if status == _SCHEDULED or not enrolled:
        return State.SCHEDULED
    if completed_on is not None:
        expiry = py_expires_on(f)
        if expiry is None:
            return State.COMPLETED
        if expiry <= today:
            return State.EXPIRED
        if expiry - today <= timedelta(days=EXPIRING_DAYS):
            return State.EXPIRING
        return State.COMPLETED
    due = _effective_due(f)
    if due is not None:
        if due < today:
            return State.OVERDUE
        if due - today <= timedelta(days=DUE_SOON_DAYS):
            return State.DUE_SOON
    return State.IN_PROGRESS if started else State.NOT_STARTED


def py_worst(states: list[str]) -> str:
    return min(states, key=SEVERITY.index)


def py_reminder(f: Facts, today: date, remind_days: list[int], refresher_sent):
    state = py_state(f, today)
    if state == State.OVERDUE:
        due = _effective_due(f)
        weeks = (today - due).days // 7
        return "overdue", f"{due}:w{weeks}"
    if state == State.EXPIRED:
        return "expired", str(py_expires_on(f))
    if state == State.EXPIRING:
        return "expiring", str(py_expires_on(f))
    open_states = (State.NOT_STARTED, State.IN_PROGRESS, State.DUE_SOON)
    refresher_due, cycle = _day(f[5]), f[7]
    if state in open_states and refresher_due:
        key = f"{refresher_due}:c{cycle}"
        if not refresher_sent(key):
            return "refresher", key
    due = _effective_due(f)
    if state in open_states and due:
        left = (due - today).days
        hit = [d for d in remind_days if left <= d]
        if hit:
            window = min(hit)
            return f"due_{window}", f"{due}"
    return None


def py_route_of(route: str, employee_has_email: bool) -> str:
    # No email to send to: the supervisor stands in, whatever the route says.
    if route in (_AUTO, _EMPLOYEE):
        return _EMPLOYEE if employee_has_email else _SUPERVISOR
    return route


def py_recipients(
    kind: str, route: str, employee_has_email: bool, notify_employee: bool, notify_supervisor: str
) -> tuple[bool, bool]:
    route = py_route_of(route, employee_has_email)
    to_employee = route in (_EMPLOYEE, _BOTH) and employee_has_email and notify_employee
    if route in (_SUPERVISOR, _BOTH):
        to_supervisor = True  # the supervisor stands in for the employee: every notice
    elif notify_supervisor == "always":
        to_supervisor = True
    else:
        to_supervisor = notify_supervisor == "overdue" and kind in ("overdue", "expired")
    return to_employee, to_supervisor


def py_deliveries(
    kind: str,
    route: str,
    employee_has_email: bool,
    notify_employee: bool,
    notify_supervisor: str,
    supervisor_has_email: bool,
) -> tuple[bool, bool]:
    to_employee, to_supervisor = py_recipients(
        kind, route, employee_has_email, notify_employee, notify_supervisor
    )
    if (
        not supervisor_has_email
        and py_route_of(route, employee_has_email) == _SUPERVISOR
        and employee_has_email
    ):
        to_employee = True  # no supervisor to reach: tell the employee directly
    return to_employee, to_supervisor and supervisor_has_email


# ---------------------------------------------------------------- public API


def add_months(day: date, months: int) -> date:
    if rs := _rust():
        return date.fromordinal(rs.add_months(day.toordinal(), months))
    return py_add_months(day, months)


def schedule(
    starts_on: date, start_offset_days: int, due_within_days: int | None
) -> tuple[date, date | None]:
    """(unlocks on, due on) for a requirement of a position starting on `starts_on`."""
    if rs := _rust():
        available, due = rs.schedule(starts_on.toordinal(), start_offset_days, due_within_days)
        return date.fromordinal(available), _day(due)
    return py_schedule(starts_on, start_offset_days, due_within_days)


def expires_on(training) -> date | None:
    if rs := _rust():
        return _day(rs.expires_on(facts(training)))
    return py_expires_on(facts(training))


def state_of(training, today: date) -> str:
    if rs := _rust():
        return rs.state(facts(training), today.toordinal())
    return py_state(facts(training), today)


def states(trainings, today: date) -> list[str]:
    """`state_of` for many trainings in one call."""
    rows = [facts(t) for t in trainings]
    if rs := _rust():
        return rs.states(rows, today.toordinal())
    return [py_state(f, today) for f in rows]


def worst(states: list[str]) -> str:
    if rs := _rust():
        return rs.worst(list(states))
    return py_worst(states)


def reminder(training, today: date, remind_days: list[int], refresher_sent):
    """(kind, dedupe suffix) of the reminder due today, if any. `refresher_sent(suffix)`
    is asked only when a refresher notice could be due."""
    if rs := _rust():
        return rs.reminder(facts(training), today.toordinal(), list(remind_days), refresher_sent)
    return py_reminder(facts(training), today, remind_days, refresher_sent)


def route_of(route: str, employee_has_email: bool) -> str:
    if rs := _rust():
        return rs.route_of(str(route), employee_has_email)
    return py_route_of(route, employee_has_email)


def recipients(
    kind: str, route: str, employee_has_email: bool, notify_employee: bool, notify_supervisor: str
) -> tuple[bool, bool]:
    if rs := _rust():
        return rs.recipients(
            kind, str(route), employee_has_email, notify_employee, str(notify_supervisor)
        )
    return py_recipients(kind, route, employee_has_email, notify_employee, notify_supervisor)


def deliveries(
    kind: str,
    route: str,
    employee_has_email: bool,
    notify_employee: bool,
    notify_supervisor: str,
    supervisor_has_email: bool,
) -> tuple[bool, bool]:
    """(email the employee, email the supervisor) for one notice, all things considered."""
    if rs := _rust():
        return rs.deliveries(
            kind,
            str(route),
            employee_has_email,
            notify_employee,
            str(notify_supervisor),
            supervisor_has_email,
        )
    return py_deliveries(
        kind, route, employee_has_email, notify_employee, notify_supervisor, supervisor_has_email
    )
