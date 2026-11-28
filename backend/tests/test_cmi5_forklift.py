"""Scenario format 2 (deductions) through the cmi5 endpoint: the forklift simulator.

The forklift sim is a driving game. It logs its milestones (start, deliveries,
shutdown) and every mistake it judged as a deduction; the server scores the run from
that log: 100 less the deductions, failed by a critical one, a strike-out or an
impossible duration. Skipped where the forge_sim wheel isn't built (rust/README.md).
"""

# ruff: noqa: F811 (the imported `lesson` fixture is requested by name)

import pytest

from apps.audit.models import AuditEntry
from apps.standards.cmi5 import FAILED, PASSED
from apps.standards.models import AuSession, AuStatement
from tests.test_cmi5 import as_, lesson, send  # noqa: F401
from tests.test_cmi5_sim import LOG, REPLAY, completed, scenario_url, started

pytest.importorskip("forge_sim")
pytestmark = pytest.mark.django_db

# The shape ForkliftSim generates for a module (Forge.cs, ForgeScenarios), trimmed.
MODULE = {
    "id": "forklift.m03",
    "format": 2,
    "passScore": 0,
    "steps": [
        {"id": "start", "points": 0, "required": True},
        {"id": "deliver-1", "points": 0, "required": True, "after": ["start"]},
        {"id": "deliver-2", "points": 0, "required": True, "after": ["deliver-1"]},
        {"id": "deliver-3", "points": 0, "required": True, "after": ["deliver-2"]},
        {"id": "shutdown", "points": 0, "required": True, "after": ["deliver-3"]},
    ],
    "deductions": [
        {"id": "no_horn", "points": 10},
        {"id": "seat_belt_off", "points": 10},
        {"id": "time_up", "points": 0},
        {"id": "struck_pedestrian", "points": 0, "critical": True},
    ],
    "maxDeductions": 3,
    "minDurationMs": 30000,
}
CLEAN = [
    (0, "start"),
    (40_000, "deliver-1"),
    (80_000, "deliver-2"),
    (120_000, "deliver-3"),
    (140_000, "shutdown"),
]


@pytest.fixture
def forklift_lesson(lesson):
    assert as_("teacher").put(scenario_url(lesson), MODULE, format="json").status_code == 200
    return lesson


def verdict(launched, verb, log, *, scaled):
    from tests.test_cmi5 import statement

    actions = [{"t": t, "step": step} for t, step in log]
    return statement(
        launched, verb, result={"score": {"scaled": scaled}, "extensions": {LOG: actions}}
    )


def test_a_run_with_two_strikes_passes_at_80(forklift_lesson):
    launched, client = started(forklift_lesson)
    log = [*CLEAN[:2], (50_000, "no_horn"), (60_000, "seat_belt_off"), *CLEAN[2:]]
    assert send(client, verdict(launched, PASSED, log, scaled=0.8)).status_code == 200
    assert completed(forklift_lesson).score == 80
    outcome = AuSession.objects.get(pk=launched["id"]).outcome
    assert [d["id"] for d in outcome["deductions"]] == ["no_horn", "seat_belt_off"]
    assert (outcome["strikes"], outcome["critical"]) == (2, None)


def test_a_strike_out_fails_and_the_lesson_stays_open(forklift_lesson):
    launched, client = started(forklift_lesson)
    log = [CLEAN[0], (3_200, "seat_belt_off"), (8_200, "seat_belt_off"), (13_200, "seat_belt_off")]
    assert send(client, verdict(launched, FAILED, log, scaled=0.7)).status_code == 200
    assert completed(forklift_lesson) is None
    session = as_("learner").get(f"/api/standards/cmi5/sessions/{launched['id']}").data
    assert (session["success"], session["score"]) == (False, 70)
    assert AuSession.objects.get(pk=launched["id"]).outcome["struckOut"] is True
    assert not AuditEntry.objects.filter(action="standards.cmi5.score_mismatch").exists()


def test_a_claimed_pass_with_a_critical_mistake_is_failed_and_audited(forklift_lesson):
    launched, client = started(forklift_lesson)
    log = [*CLEAN[:2], (45_000, "struck_pedestrian"), *CLEAN[2:]]
    forged = verdict(launched, PASSED, log, scaled=1)
    assert send(client, forged).status_code == 200
    assert completed(forklift_lesson) is None
    stored = AuStatement.objects.get(statement_id=forged["id"])
    assert stored.verb == FAILED
    assert stored.payload["result"]["extensions"][REPLAY]["claimed"]["passed"] is True
    assert AuditEntry.objects.filter(action="standards.cmi5.score_mismatch").count() == 1


def test_a_log_too_fast_to_have_been_driven_fails(forklift_lesson):
    launched, client = started(forklift_lesson)
    quick = [(t // 10, step) for t, step in CLEAN]
    assert send(client, verdict(launched, PASSED, quick, scaled=1)).status_code == 200
    assert completed(forklift_lesson) is None
    assert AuSession.objects.get(pk=launched["id"]).outcome["tooFast"] is True


def test_a_mistake_the_scenario_does_not_know_is_a_bad_log(forklift_lesson):
    launched, client = started(forklift_lesson)
    log = [*CLEAN, (150_000, "made_up")]
    assert send(client, verdict(launched, PASSED, log, scaled=1)).status_code == 400


VIOLATION = "https://soteriaforge.com/xapi/extensions/forklift-violation"


def test_the_session_carries_the_debrief_the_learner_sees(forklift_lesson):
    from tests.test_cmi5 import statement

    launched, client = started(forklift_lesson)
    detail = {"code": "seat_belt_off", "points": 10, "skill": "02 Belt on and start-up", "t": 3.2}
    event = statement(
        launched,
        "https://soteriaforge.com/xapi/verbs/violated",
        result={"extensions": {VIOLATION: detail}},
    )
    event["verb"]["display"] = {"en-US": "Tried to move with the seat belt off"}
    assert send(client, event).status_code == 200
    url = f"/api/standards/cmi5/sessions/{launched['id']}"
    mid = as_("learner").get(url).data
    assert mid["verdict"] is None, "no verdict before the run is judged"
    assert mid["events"] == [
        {
            "verb": "violated",
            "display": "Tried to move with the seat belt off",
            "extensions": {VIOLATION: detail},
        }
    ]

    log = [CLEAN[0], (3_200, "seat_belt_off"), (8_200, "seat_belt_off"), (13_200, "seat_belt_off")]
    assert send(client, verdict(launched, FAILED, log, scaled=0.7)).status_code == 200
    after = as_("learner").get(url).data
    assert [e["verb"] for e in after["events"]] == ["violated"], "lifecycle verbs are not events"
    assert after["verdict"]["score"] == 70
    assert after["verdict"]["struckOut"] is True
    assert after["verdict"]["missedRequired"] == ["deliver-1", "deliver-2", "deliver-3", "shutdown"]
    assert "completedSteps" not in after["verdict"]
    assert as_("peer").get(url).status_code == 404, "only the learner's own run"
