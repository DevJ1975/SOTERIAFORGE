"""Two-step sign-in (SOC 2 CC6.1): enrolment, the sign-in challenge, enforcement."""

import re

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from apps.accounts import mfa
from apps.accounts.models import Member, MfaFactor, Role
from apps.accounts.tokens import issue_access
from apps.audit.models import AuditEntry
from conftest import client_for, make_member

PASSWORD = "correct horse battery staple"


def with_password(member: Member) -> Member:
    member.set_password(PASSWORD)
    member.save()
    return member


def enrol(member: Member) -> tuple[str, list[str]]:
    """Turn MFA on for `member`; returns the secret and recovery codes."""
    secret = mfa.begin_setup(member)
    codes = mfa.confirm_setup(member, mfa.code_at(secret, mfa.current_step()))
    # Leave the current step unused, so the next sign-in code is accepted.
    MfaFactor.objects.filter(member=member).update(last_step=mfa.current_step() - 2)
    return secret, codes


def now_code(secret: str) -> str:
    return mfa.code_at(secret, mfa.current_step())


def login(email: str, tenant: str = "acme"):
    client = APIClient()
    res = client.post(
        "/api/auth/login",
        {"email": email, "password": PASSWORD, "tenant": tenant},
        format="json",
    )
    return client, res


@pytest.fixture
def admin(acme):
    return with_password(make_member(acme, "boss", role=Role.TENANT_ADMIN))


def test_totp_matches_rfc6238_reference_vector():
    # RFC 6238 appendix B, SHA-1, T = 59s -> 94287082 (8 digits); we use the last 6.
    import base64

    secret = base64.b32encode(b"12345678901234567890").decode()
    assert mfa.code_at(secret, 59 // 30) == "287082"


def test_secret_is_encrypted_at_rest(admin):
    secret = mfa.begin_setup(admin)
    stored = MfaFactor.objects.get(member=admin).secret
    assert secret not in stored and mfa.decrypt(stored) == secret


def test_setting_an_encryption_key_later_keeps_old_secrets_readable(admin, settings):
    from cryptography.fernet import Fernet

    secret = mfa.begin_setup(admin)
    stored = MfaFactor.objects.get(member=admin).secret
    settings.FIELD_ENCRYPTION_KEY = Fernet.generate_key().decode()
    mfa._fernet.cache_clear()
    try:
        assert mfa.decrypt(stored) == secret
        fresh = mfa.encrypt("x")
        assert Fernet(settings.FIELD_ENCRYPTION_KEY.encode()).decrypt(fresh.encode()) == b"x"
    finally:
        mfa._fernet.cache_clear()


def test_enrolment_flow_returns_qr_and_recovery_codes(admin):
    api = client_for(issue_access(admin), tenant="acme")
    setup = api.post("/api/auth/mfa/setup")
    assert setup.status_code == 200
    assert setup.data["otpauthUri"].startswith("otpauth://totp/Soteria%20Forge")
    assert setup.data["qrSvg"].startswith("<svg")

    bad = api.post("/api/auth/mfa/confirm", {"code": "000000"}, format="json")
    assert bad.status_code == 400

    done = api.post(
        "/api/auth/mfa/confirm", {"code": now_code(setup.data["secret"])}, format="json"
    )
    assert done.status_code == 200
    assert len(done.data["recoveryCodes"]) == mfa.RECOVERY_CODE_COUNT
    assert mfa.is_enabled(admin)
    assert AuditEntry.objects.filter(action="auth.mfa.enabled", target_id=str(admin.pk)).exists()
    me = api.get("/api/me")
    assert me.data["mfa"]["enabled"] is True
    assert me.data["mfa"]["recoveryCodesLeft"] == mfa.RECOVERY_CODE_COUNT


def test_login_with_mfa_needs_the_second_step(admin):
    secret, _ = enrol(admin)
    client, res = login("boss@example.com")
    assert res.status_code == 200
    assert res.data["mfaRequired"] is True and "access" not in res.data
    assert "forge_refresh" not in res.cookies

    wrong = client.post(
        "/api/auth/mfa/verify", {"challenge": res.data["challenge"], "code": "123456"}
    )
    assert wrong.status_code == 401
    ok = client.post(
        "/api/auth/mfa/verify",
        {"challenge": res.data["challenge"], "code": now_code(secret)},
        format="json",
    )
    assert ok.status_code == 200 and ok.data["access"]
    assert "forge_refresh" in ok.cookies
    actions = list(
        AuditEntry.objects.filter(target_id=str(admin.pk)).values_list("action", flat=True)
    )
    assert {"auth.password.verified", "auth.mfa.failed", "auth.login"} <= set(actions)


def test_a_code_cannot_be_replayed(admin):
    secret, _ = enrol(admin)
    code = now_code(secret)
    client, res = login("boss@example.com")
    first = client.post("/api/auth/mfa/verify", {"challenge": res.data["challenge"], "code": code})
    assert first.status_code == 200
    _, res2 = login("boss@example.com")
    again = client.post("/api/auth/mfa/verify", {"challenge": res2.data["challenge"], "code": code})
    assert again.status_code == 401


def test_recovery_code_works_once(admin):
    _, codes = enrol(admin)
    client, res = login("boss@example.com")
    ok = client.post(
        "/api/auth/mfa/verify", {"challenge": res.data["challenge"], "code": codes[0].upper()}
    )
    assert ok.status_code == 200
    _, res2 = login("boss@example.com")
    again = client.post(
        "/api/auth/mfa/verify", {"challenge": res2.data["challenge"], "code": codes[0]}
    )
    assert again.status_code == 401
    assert mfa.recovery_codes_left(admin) == mfa.RECOVERY_CODE_COUNT - 1


def test_wrong_codes_count_toward_lockout(admin, settings):
    enrol(admin)
    client, res = login("boss@example.com")
    for _ in range(settings.AUTH_LOCKOUT_ATTEMPTS):
        client.post("/api/auth/mfa/verify", {"challenge": res.data["challenge"], "code": "000000"})
    locked = client.post(
        "/api/auth/mfa/verify", {"challenge": res.data["challenge"], "code": "000000"}
    )
    assert locked.status_code == 429
    assert AuditEntry.objects.filter(action="auth.lockout", target_id=str(admin.pk)).exists()


def test_challenge_dies_with_a_password_change(admin):
    secret, _ = enrol(admin)
    client, res = login("boss@example.com")
    admin.set_password("another long password 42")
    admin.save()
    stale = client.post(
        "/api/auth/mfa/verify", {"challenge": res.data["challenge"], "code": now_code(secret)}
    )
    assert stale.status_code == 401


def test_forged_challenge_is_refused(admin):
    enrol(admin)
    res = APIClient().post("/api/auth/mfa/verify", {"challenge": "nope", "code": "123456"})
    assert res.status_code == 401


@override_settings(MFA_ENFORCED=True)
def test_admins_without_mfa_can_only_enrol(admin):
    api = client_for(issue_access(admin), tenant="acme")
    blocked = api.get("/api/members")
    assert blocked.status_code == 403
    assert blocked.data["detail"].code == "mfa_enrolment_required"
    me = api.get("/api/me")
    assert me.status_code == 200 and me.data["mfa"]["enrolmentPending"] is True
    assert api.post("/api/auth/mfa/setup").status_code == 200

    enrol(admin)
    assert api.get("/api/members").status_code == 200


@override_settings(MFA_ENFORCED=True)
def test_learners_are_not_forced(acme):
    learner = make_member(acme, "ada")
    api = client_for(issue_access(learner), tenant="acme")
    assert api.get("/api/me").data["mfa"] == {
        "enabled": False,
        "required": False,
        "enrolmentPending": False,
        "recoveryCodesLeft": 0,
    }


def test_required_roles_cannot_switch_mfa_off(admin):
    secret, _ = enrol(admin)
    api = client_for(issue_access(admin), tenant="acme")
    res = api.post(
        "/api/auth/mfa/disable", {"password": PASSWORD, "code": now_code(secret)}, format="json"
    )
    assert res.status_code == 403


def test_optional_mfa_can_be_switched_off(acme):
    learner = with_password(make_member(acme, "ada"))
    secret, _ = enrol(learner)
    api = client_for(issue_access(learner), tenant="acme")
    res = api.post(
        "/api/auth/mfa/disable", {"password": PASSWORD, "code": now_code(secret)}, format="json"
    )
    assert res.status_code == 204 and not mfa.is_enabled(learner)


def test_recovery_codes_can_be_replaced(admin):
    secret, old = enrol(admin)
    api = client_for(issue_access(admin), tenant="acme")
    res = api.post("/api/auth/mfa/recovery-codes", {"code": now_code(secret)}, format="json")
    assert res.status_code == 200 and set(res.data["recoveryCodes"]).isdisjoint(old)


def test_admin_resets_a_members_mfa(admin, acme):
    instructor = with_password(make_member(acme, "ivy", role=Role.INSTRUCTOR))
    enrol(instructor)
    api = client_for(issue_access(admin), tenant="acme")
    res = api.post(f"/api/members/{instructor.pk}/mfa/reset")
    assert res.status_code == 204 and not mfa.is_enabled(instructor)
    entry = AuditEntry.objects.get(action="auth.mfa.reset")
    assert entry.actor_id == admin.pk and entry.target_id == str(instructor.pk)


def test_admin_cannot_reset_a_peer_admin(admin, acme):
    peer = with_password(make_member(acme, "peer", role=Role.TENANT_ADMIN))
    enrol(peer)
    api = client_for(issue_access(admin), tenant="acme")
    assert api.post(f"/api/members/{peer.pk}/mfa/reset").status_code == 403
    assert mfa.is_enabled(peer)


def test_admin_cannot_reset_another_tenants_member(admin, lakewood):
    other = make_member(lakewood, "zed")
    enrol(other)
    api = client_for(issue_access(admin), tenant="acme")
    assert api.post(f"/api/members/{other.pk}/mfa/reset").status_code == 404


def test_provisioning_uri_names_the_account(admin):
    uri = mfa.provisioning_uri(admin, "ABCDEF")
    assert re.search(r"Soteria%20Forge%3Aboss%40example\.com", uri)
