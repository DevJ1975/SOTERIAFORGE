"""The Rust training matrix rules (`forge_matrix`) give the same answers as the Python copy.

Thousands of generated trainings, plus the edges (month ends, leap days, the 7/1-day
windows, weekly overdue keys), go through both engines and must agree exactly.
"""

import random
from datetime import date, timedelta

import pytest

from apps.workforce import rules

forge_matrix = pytest.importorskip("forge_matrix")

STATUSES = ["scheduled", "active", "not_required"]
ROUTES = ["auto", "employee", "supervisor", "both"]
POLICIES = ["always", "overdue", "never"]
KINDS = ["due_7", "due_1", "overdue", "expired", "expiring", "refresher"]
TODAY = date(2027, 3, 1)


def _maybe(rng, value, chance=0.75):
    return value if rng.random() < chance else None


def _facts(rng) -> rules.Facts:
    around = TODAY.toordinal()
    completed = _maybe(rng, around - rng.randint(0, 800), 0.4)
    return (
        rng.choice(STATUSES),
        rng.random() < 0.85,
        completed,
        _maybe(rng, rng.choice([0, 1, 6, 12, 24, 36]), 0.6),
        _maybe(rng, around + rng.randint(-60, 60)),
        _maybe(rng, around + rng.randint(-40, 40), 0.3),
        rng.random() < 0.5,
        rng.randint(1, 4),
    )


CASES = [_facts(random.Random(seed)) for seed in range(4000)]  # noqa: S311 (test data)
DAYS = [TODAY + timedelta(days=n) for n in (-30, -8, -7, -1, 0, 1, 6, 7, 8, 13, 14, 29, 30, 31)]


def test_engine_picks_rust_when_installed(settings):
    settings.FORGE_MATRIX_ENGINE = "auto"
    assert rules.engine() == "rust"
    settings.FORGE_MATRIX_ENGINE = "python"
    assert rules.engine() == "python"


def test_add_months_and_iso_dates_agree():
    start = date(2023, 12, 1)
    for n in range(0, 2000, 3):
        day = start + timedelta(days=n)
        for months in (0, 1, 2, 3, 6, 11, 12, 13, 24, 36, 120):
            assert forge_matrix.add_months(day.toordinal(), months) == (
                rules.py_add_months(day, months).toordinal()
            ), (day, months)


def test_schedule_agrees():
    for offset in (0, 1, 30, 365):
        for due_within in (None, 0, 1, 14, 90):
            got = forge_matrix.schedule(TODAY.toordinal(), offset, due_within)
            available, due = rules.py_schedule(TODAY, offset, due_within)
            assert got == (available.toordinal(), due and due.toordinal())


@pytest.mark.parametrize("today", DAYS, ids=str)
def test_state_expiry_and_reminders_agree(today):
    remind = [7, 1]
    rows = [f for f in CASES]
    assert forge_matrix.states(rows, today.toordinal()) == [rules.py_state(f, today) for f in rows]
    for f in rows:
        expiry = forge_matrix.expires_on(f)
        py_expiry = rules.py_expires_on(f)
        assert expiry == (py_expiry and py_expiry.toordinal()), f
        for sent in (False, True):
            asked_rs, asked_py = [], []

            def ask(log, sent=sent):
                return lambda key: log.append(key) or sent

            got = forge_matrix.reminder(f, today.toordinal(), remind, ask(asked_rs))
            want = rules.py_reminder(f, today, remind, ask(asked_py))
            assert got == want, (f, today, sent)
            # The refresher lookup (a database query) is made exactly as often.
            assert asked_rs == asked_py


def test_custom_reminder_windows_agree():
    for remind in ([], [30], [14, 7, 3, 1], [90, 1]):
        for f in CASES[:500]:
            for today in DAYS:
                got = forge_matrix.reminder(f, today.toordinal(), remind, lambda _: False)
                assert got == rules.py_reminder(f, today, remind, lambda _: False)


def test_worst_agrees():
    rng = random.Random(7)  # noqa: S311 (test data)
    for _ in range(500):
        states = rng.sample(rules.SEVERITY, rng.randint(1, len(rules.SEVERITY)))
        assert forge_matrix.worst(states) == rules.py_worst(states)
    with pytest.raises(ValueError):
        forge_matrix.worst(["nope"])


def test_recipients_and_deliveries_agree():
    for kind in KINDS:
        for route in ROUTES:
            for has_email in (True, False):
                for notify_employee in (True, False):
                    for policy in POLICIES:
                        args = (kind, route, has_email, notify_employee, policy)
                        assert forge_matrix.recipients(*args) == rules.py_recipients(*args)
                        assert forge_matrix.route_of(route, has_email) == rules.py_route_of(
                            route, has_email
                        )
                        for boss in (True, False):
                            assert forge_matrix.deliveries(*args, boss) == rules.py_deliveries(
                                *args, boss
                            )


def test_refresher_lookup_errors_propagate():
    f = ("active", True, None, None, TODAY.toordinal() + 20, TODAY.toordinal() + 20, False, 2)

    def boom(_key):
        raise RuntimeError("db down")

    with pytest.raises(RuntimeError, match="db down"):
        forge_matrix.reminder(f, TODAY.toordinal(), [7, 1], boom)
