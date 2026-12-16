"""A tenant connects its own LRS and Forge sends its training records there."""

import base64
import json
import socket

import httpx
import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.accounts.models import Role
from apps.audit.models import AuditEntry
from apps.learning.models import Enrollment
from apps.learning.progress import complete_lesson, start_new_cycle
from apps.standards import lrs
from apps.standards.models import LrsConnection, Statement
from apps.tenants import rls
from conftest import client_for, make_member, sign_in
from tests.content import FAILING, PASSING, build_course

pytestmark = pytest.mark.django_db

ENDPOINT = "https://lrs.example.com/data/xAPI"


class FakeLrs:
    """Stands in for the network: records requests, answers with `status`."""

    def __init__(self):
        self.requests: list[httpx.Request] = []
        self.status = {"GET": 200, "PUT": 204}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(self.status[request.method])


@pytest.fixture
def fake(monkeypatch, settings):
    settings.XAPI_RECORDING_ENABLED = False
    settings.XAPI_LRS_ENDPOINT = ""
    settings.XAPI_LRS_AUTH = ""
    server = FakeLrs()
    monkeypatch.setattr(lrs, "TRANSPORT", httpx.MockTransport(server))
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, **kw: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.215.14", port))
        ],
    )
    return server


@pytest.fixture
def setup(lakewood, fake):
    teacher = make_member(lakewood, "teacher", Role.INSTRUCTOR)
    make_member(lakewood, "boss", Role.TENANT_ADMIN)
    learner = make_member(lakewood, "learner")
    content = build_course(lakewood, teacher)
    content.enrollment = Enrollment.objects.create(
        tenant=lakewood, course=content.course, member=learner
    )
    return content


def as_(uid):
    return client_for(sign_in(uid))


def connect(**overrides):
    body = {"endpoint": ENDPOINT, "key": "forge-key", "secret": "s3cret!", **overrides}
    return as_("boss").put("/api/standards/lrs", body, format="json")


def verbs():
    return sorted(
        (row.event_key.split(":")[0], row.payload["verb"]["id"].rsplit("/", 1)[-1])
        for row in Statement.objects.all()
    )


def test_only_tenant_admins_connect_and_the_secret_is_never_returned(setup, fake):
    assert as_("teacher").get("/api/standards/lrs").status_code == 403
    assert as_("learner").put("/api/standards/lrs", {}, format="json").status_code == 403
    assert as_("boss").get("/api/standards/lrs").data["connected"] is False

    response = connect()
    assert response.status_code == 200, response.data
    data = response.data
    assert data["connected"] and data["enabled"] and data["hasSecret"]
    assert data["endpoint"] == ENDPOINT and data["key"] == "forge-key"
    assert "s3cret" not in json.dumps(data, default=str)
    # Saving tested the connection: one read of the statements resource, nothing written.
    assert data["lastCheck"]["ok"] is True
    (check,) = fake.requests
    assert check.method == "GET" and check.url.path == "/data/xAPI/statements"
    assert check.url.host == "93.184.215.14"  # the checked address, not a second lookup
    assert check.headers["host"] == "lrs.example.com"
    assert check.extensions["sni_hostname"] == "lrs.example.com"
    assert check.headers["x-experience-api-version"] == "1.0.3"
    expected = base64.b64encode(b"forge-key:s3cret!").decode()
    assert check.headers["authorization"] == f"Basic {expected}"

    row = LrsConnection.objects.get()
    assert "s3cret" not in row.secret
    assert AuditEntry.objects.filter(action="standards.lrs.saved").count() == 1
    assert "s3cret" not in str(AuditEntry.objects.get(action="standards.lrs.saved").details)


def test_a_pasted_statements_url_is_trimmed_to_the_xapi_base(setup):
    assert connect(endpoint=ENDPOINT + "/statements/").data["endpoint"] == ENDPOINT


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://lrs.example.com/xapi",
        "https://user:pw@lrs.example.com/xapi",
        "https://lrs.example.com/xapi?x=1",
        "https://10.0.0.5/xapi",
        "https://localhost/xapi",
        "not a url",
    ],
)
def test_unsafe_addresses_are_refused(setup, endpoint):
    response = connect(endpoint=endpoint)
    assert response.status_code == 400
    assert "endpoint" in response.data
    assert not LrsConnection.objects.exists()


def test_a_host_on_a_private_network_fails_the_check_without_a_request(setup, fake, monkeypatch):
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, **kw: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.1.2.3", port))],
    )
    data = connect().data
    assert data["lastCheck"]["ok"] is False
    assert "isn't a public address" in data["lastCheck"]["message"]
    assert fake.requests == []


def test_bad_credentials_show_in_the_check(setup, fake):
    fake.status["GET"] = 401
    data = connect().data
    assert data["lastCheck"]["ok"] is False
    assert "refused the key and secret" in data["lastCheck"]["message"]
    fake.status["GET"] = 200
    data = as_("boss").post("/api/standards/lrs/check").data
    assert data["lastCheck"]["ok"] is True


def test_a_new_address_needs_the_secret_again(setup):
    assert connect().status_code == 200
    # Same address: a blank secret keeps the stored one.
    assert connect(secret="", key="new-key").status_code == 200
    # Another address can't reuse the stored secret.
    response = connect(endpoint="https://evil.example.net/xapi", secret="")
    assert response.status_code == 400 and "secret" in response.data
    assert LrsConnection.objects.get().endpoint == ENDPOINT


def test_records_are_queued_only_while_connected(setup):
    url = f"/api/lessons/{setup.exam.pk}/attempts"
    assert as_("learner").post(url, {"responses": FAILING}, format="json").status_code == 200
    assert not Statement.objects.exists()  # nothing to send them to

    connect()
    assert as_("learner").post(url, {"responses": PASSING}, format="json").status_code == 200
    complete_lesson(setup.enrollment, setup.video)
    complete_lesson(setup.enrollment, setup.checked)
    assert verbs() == [
        ("course-attempted", "attempted"),
        ("course-completed", "completed"),
        ("lesson-completed", "completed"),
        ("lesson-completed", "completed"),
        ("lesson-completed", "completed"),
        ("quiz-attempt", "passed"),
    ]
    started = Statement.objects.get(event_key__startswith="course-attempted").payload
    assert started["object"]["definition"]["name"] == {"en-US": "AI Cyber Defender"}
    assert "result" not in started
    quiz = Statement.objects.get(event_key__startswith="quiz-attempt").payload
    assert quiz["result"]["score"]["raw"] == 100
    assert quiz["object"]["definition"]["name"] == {"en-US": "Knowledge check 5"}
    assert "learner@example.com" not in json.dumps([s.payload for s in Statement.objects.all()])

    as_("boss").put(
        "/api/standards/lrs",
        {"endpoint": ENDPOINT, "key": "forge-key", "enabled": False},
        format="json",
    )
    other = make_member(setup.course.tenant, "other")
    enrollment = Enrollment.objects.create(
        tenant=setup.course.tenant, course=setup.course, member=other
    )
    before = Statement.objects.count()
    complete_lesson(enrollment, setup.video)
    assert Statement.objects.count() == before


def test_a_refresher_pass_is_sent_again(setup):
    connect()
    for lesson in (setup.video, setup.checked, setup.exam):
        complete_lesson(setup.enrollment, lesson)
    assert verbs().count(("course-completed", "completed")) == 1
    start_new_cycle(setup.enrollment)
    setup.enrollment.refresh_from_db()
    for lesson in (setup.video, setup.checked, setup.exam):
        complete_lesson(setup.enrollment, lesson)
    assert verbs().count(("course-completed", "completed")) == 2
    assert verbs().count(("course-attempted", "attempted")) == 2
    second = Statement.objects.get(event_key__endswith=":c2", event_key__startswith="course-c")
    assert (
        second.payload["context"]["extensions"]["https://soteriaforge.com/xapi/extensions/cycle"]
        == 2
    )


def test_delivery_goes_to_the_tenants_own_lrs(setup, fake, acme, settings):
    connect()
    complete_lesson(setup.enrollment, setup.video)
    # Another tenant's events (recorded platform-wide) wait for the platform LRS.
    settings.XAPI_RECORDING_ENABLED = True
    other = make_member(acme, "acme-learner")
    acme_course = build_course(acme, make_member(acme, "acme-teacher", Role.INSTRUCTOR))
    complete_lesson(
        Enrollment.objects.create(tenant=acme, course=acme_course.course, member=other),
        acme_course.video,
    )
    fake.requests.clear()

    call_command("forward_xapi")  # no platform LRS: not an error while a tenant has one

    ours = Statement.objects.filter(tenant_id="lakewood")
    assert ours.count() == 2 and all(s.delivered_at for s in ours)
    assert not Statement.objects.filter(tenant_id="acme", delivered_at__isnull=False).exists()
    assert {r.method for r in fake.requests} == {"PUT"}
    sent = {r.url.params["statementId"]: json.loads(r.content) for r in fake.requests}
    assert set(sent) == {str(s.pk) for s in ours}
    assert all(r.headers["content-type"] == "application/json" for r in fake.requests)

    status = as_("boss").get("/api/standards/lrs").data["delivery"]
    assert (status["pending"], status["delivered"], status["failing"]) == (0, 2, 0)


def test_failures_back_off_and_retry_on_request(setup, fake):
    connect()
    complete_lesson(setup.enrollment, setup.video)
    fake.status["PUT"] = 500
    call_command("forward_xapi")
    rows = Statement.objects.all()
    assert all(r.last_error == "LRS HTTP 500" and r.next_attempt_at > timezone.now() for r in rows)
    status = as_("boss").get("/api/standards/lrs").data["delivery"]
    assert status["failing"] == 2 and status["lastError"] == "LRS HTTP 500"

    fake.status["PUT"] = 204
    call_command("forward_xapi")  # backing off: nothing due
    assert not Statement.objects.filter(delivered_at__isnull=False).exists()
    assert as_("teacher").post("/api/standards/lrs/retry").status_code == 403
    as_("boss").post("/api/standards/lrs/retry")
    call_command("forward_xapi")
    assert not Statement.objects.filter(delivered_at__isnull=True).exists()


def test_disconnecting_removes_the_connection(setup):
    connect()
    assert as_("boss").delete("/api/standards/lrs").status_code == 204
    assert not LrsConnection.objects.exists()
    assert AuditEntry.objects.filter(action="standards.lrs.removed").exists()


def test_connections_are_isolated_between_tenants(setup, acme):
    connect()
    make_member(acme, "acme-boss", Role.TENANT_ADMIN)
    other = client_for(sign_in("acme-boss"), "acme")
    assert other.get("/api/standards/lrs").data["connected"] is False
    rls.set_bypass(False)
    rls.set_tenant("acme")
    assert not LrsConnection.objects.exists()


def test_learners_can_be_identified_by_work_email(setup, lakewood):
    from apps.standards import events

    assert connect().data["identifyBy"] == "account"
    assert connect(identifyBy="email", secret="").data["identifyBy"] == "email"
    complete_lesson(setup.enrollment, setup.video)
    actors = {json.dumps(s.payload["actor"], sort_keys=True) for s in Statement.objects.all()}
    assert actors == {'{"mbox": "mailto:learner@example.com", "objectType": "Agent"}'}

    # PIN-only staff have no email: they are still sent by account.
    pin_only = make_member(lakewood, "pin")
    pin_only.email = ""
    pin_only.username = "pin-only"
    pin_only.save()
    enrollment = Enrollment.objects.create(tenant=lakewood, course=setup.course, member=pin_only)
    complete_lesson(enrollment, setup.video)
    row = Statement.objects.get(event_key__startswith=f"lesson-completed:{enrollment.pk}")
    assert row.payload["actor"]["account"]["name"] == str(pin_only.pk)

    # Statements a simulator or game sent are restated the same way.
    stamped = {
        "id": "8f1e6c9a-4b1d-4c55-9c39-2f6f8d0f8a11",
        "actor": events._actor(setup.enrollment.member_id),
        "verb": {"id": events.VERB + "passed"},
        "object": {"objectType": "Activity", "id": "https://soteriaforge.com/xapi/lessons/x"},
        "stored": "2026-12-10T00:00:00Z",
    }
    events.au_statement_events(lakewood.pk, [stamped])
    au = Statement.objects.get(event_key="au:" + stamped["id"]).payload
    assert au["actor"] == {"objectType": "Agent", "mbox": "mailto:learner@example.com"}
    assert "stored" not in au


def test_bad_identify_choice_is_refused(setup):
    assert connect(identifyBy="name").status_code == 400
