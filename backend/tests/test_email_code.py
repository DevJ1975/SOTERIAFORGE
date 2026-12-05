"""Work email + emailed code sign-in for the iPhone / iPad app (apps/accounts/email_code.py)."""

import re

import pytest
from django.core import mail

from apps.accounts.models import EmailSignInCode, Member, Role
from apps.audit.models import AuditEntry
from apps.tenants.models import Tenant
from conftest import client_for, make_member

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _no_throttles(settings):
    settings.REST_FRAMEWORK = {
        **settings.REST_FRAMEWORK,
        "DEFAULT_THROTTLE_RATES": {
            **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
            "email_code_start": "1000/min",
            "email_code_verify": "1000/min",
        },
    }
    settings.AUTH_EMAIL_CODE_RESEND_SECONDS = 0


def _start(email):
    return client_for().post("/api/auth/email/start", {"email": email}, format="json")


def _code_from_mail() -> str:
    return re.search(r"\b(\d{6})\b", mail.outbox[-1].subject).group(1)


def _verify(email, code, **extra):
    return client_for().post(
        "/api/auth/email/verify", {"email": email, "code": code, **extra}, format="json"
    )


def test_one_tenant_signs_in_with_the_emailed_code(lakewood):
    member = make_member(lakewood, "marcus")
    assert _start("Marcus@Example.com").status_code == 202
    res = _verify("marcus@example.com", _code_from_mail())
    assert res.status_code == 200
    body = res.json()
    assert body["access"] and body["refresh"]  # the app keeps it in the Keychain
    me = client_for(body["access"]).get("/api/me").json()
    assert me["tenant"]["id"] == "lakewood"
    assert AuditEntry.objects.filter(action="auth.login", target_id=str(member.pk)).exists()


def test_start_answers_the_same_for_an_unknown_email(lakewood):
    make_member(lakewood, "marcus")
    known, unknown = _start("marcus@example.com"), _start("nobody@example.com")
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    assert len(mail.outbox) == 1


def test_a_wrong_code_fails_and_the_code_burns_after_five_tries(lakewood):
    make_member(lakewood, "marcus")
    _start("marcus@example.com")
    code = _code_from_mail()
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        assert _verify("marcus@example.com", wrong).status_code == 401
    assert _verify("marcus@example.com", code).status_code == 401


def test_a_code_works_once(lakewood):
    make_member(lakewood, "marcus")
    _start("marcus@example.com")
    code = _code_from_mail()
    assert _verify("marcus@example.com", code).status_code == 200
    assert _verify("marcus@example.com", code).status_code == 401


def test_a_new_code_replaces_the_old_one(lakewood):
    make_member(lakewood, "marcus")
    _start("marcus@example.com")
    first = _code_from_mail()
    _start("marcus@example.com")
    second = _code_from_mail()
    if first != second:
        assert _verify("marcus@example.com", first).status_code == 401
    assert _verify("marcus@example.com", second).status_code == 200


def test_an_expired_code_fails(lakewood, settings):
    make_member(lakewood, "marcus")
    settings.AUTH_EMAIL_CODE_TTL = 0
    _start("marcus@example.com")
    assert _verify("marcus@example.com", _code_from_mail()).status_code == 401


def test_an_email_in_two_tenants_picks_one_after_the_code(lakewood, acme):
    make_member(lakewood, "marcus")
    make_member(acme, "marcus")
    _start("marcus@example.com")
    res = _verify("marcus@example.com", _code_from_mail())
    assert res.status_code == 200
    body = res.json()
    assert body["chooseTenant"] is True
    assert "access" not in body
    assert {t["id"] for t in body["tenants"]} == {"lakewood", "acme"}

    chosen = client_for().post(
        "/api/auth/email/choose", {"ticket": body["ticket"], "tenant": "acme"}, format="json"
    )
    assert chosen.status_code == 200
    me = client_for(chosen.json()["access"]).get("/api/me").json()
    assert me["tenant"]["id"] == "acme"

    again = client_for().post(
        "/api/auth/email/choose", {"ticket": body["ticket"], "tenant": "lakewood"}, format="json"
    )
    assert again.status_code == 401  # the ticket works once


def test_choose_refuses_a_tenant_that_is_not_theirs(lakewood, acme):
    make_member(lakewood, "marcus")
    make_member(acme, "marcus")
    Tenant.objects.create(id="other", name="Other", status="active")
    _start("marcus@example.com")
    ticket = _verify("marcus@example.com", _code_from_mail()).json()["ticket"]
    res = client_for().post(
        "/api/auth/email/choose", {"ticket": ticket, "tenant": "other"}, format="json"
    )
    assert res.status_code == 400


def test_a_forged_ticket_is_refused(lakewood):
    res = client_for().post(
        "/api/auth/email/choose", {"ticket": "forged", "tenant": "lakewood"}, format="json"
    )
    assert res.status_code == 401


def test_staff_get_a_use_your_password_email_not_a_code(lakewood):
    make_member(lakewood, "dana", role=Role.TENANT_ADMIN)
    assert _start("dana@example.com").status_code == 202
    assert len(mail.outbox) == 1
    assert "password" in mail.outbox[0].subject.lower()
    assert not EmailSignInCode.objects.exists()


def test_deactivated_members_and_inactive_tenants_get_nothing(lakewood):
    make_member(lakewood, "marcus", status=Member.Status.DEACTIVATED)
    paused = Tenant.objects.create(id="paused", name="Paused", status="suspended")
    make_member(paused, "wile")
    _start("marcus@example.com")
    _start("wile@example.com")
    assert mail.outbox == []


def test_an_invited_learner_becomes_active(lakewood):
    member = make_member(lakewood, "marcus", status=Member.Status.INVITED)
    _start("marcus@example.com")
    assert _verify("marcus@example.com", _code_from_mail()).status_code == 200
    member.refresh_from_db()
    assert member.status == Member.Status.ACTIVE


def test_the_code_is_never_stored_in_clear(lakewood):
    make_member(lakewood, "marcus")
    _start("marcus@example.com")
    code = _code_from_mail()
    row = EmailSignInCode.objects.get()
    assert code not in row.code_hash


def test_the_app_origin_may_call_the_api(lakewood):
    res = client_for().options(
        "/api/auth/email/start",
        headers={"origin": "capacitor://localhost", "access-control-request-method": "POST"},
    )
    assert res["access-control-allow-origin"] == "capacitor://localhost"
