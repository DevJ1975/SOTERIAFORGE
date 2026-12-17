"""Sign-in guards: per-tenant PIN budget, no lockout enumeration, known devices,
per-method and escalating locks, and CORS for non-app subdomains (audit findings 1-5)."""

from datetime import timedelta

import pytest
from django.conf import settings
from django.core import mail
from django.test import Client
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Member, PinFailure, Role
from apps.audit.models import AuditEntry
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db

PIN = "482613"


@pytest.fixture
def admin(acme):
    make_member(acme, "boss", Role.TENANT_ADMIN)
    return client_for(sign_in("boss"), tenant="acme")


def add(admin, username, pin=PIN, **body):
    res = admin.post(
        "/api/members/pin",
        {"displayName": username, "username": username, "pin": pin, **body},
        format="json",
    )
    assert res.status_code == 201, res.data
    return Member.objects.get(username=username)


def pin_login(username, pin, on=None, **extra):
    """Sign in from the browser `on` (a fresh one, an unknown device, by default)."""
    return (on or APIClient()).post(
        "/api/auth/pin",
        {"username": username, "pin": pin, "tenant": "acme", **extra},
        format="json",
    )


def fail_until_locked(username, on=None):
    for _ in range(settings.AUTH_LOCKOUT_ATTEMPTS):
        assert pin_login(username, "000001", on).status_code == 401


# --- finding 2: a lock doesn't reveal that a username exists ---------------------------
def test_locked_and_unknown_usernames_get_the_same_answer(admin):
    add(admin, "real.user")
    real = [pin_login("real.user", "000001") for _ in range(7)]
    fake = [pin_login("nobody.here", "000001") for _ in range(7)]
    assert {r.status_code for r in real + fake} == {401}
    assert {r.data["detail"] for r in real} == {r.data["detail"] for r in fake}
    assert Member.objects.get(username="real.user").pin_locked_until is not None


def test_locked_email_sign_in_answers_like_a_wrong_password(acme):
    member = make_member(acme, "ada")
    member.set_password("a long passphrase")
    member.save()

    def login(email, password):
        return APIClient().post(
            "/api/auth/login",
            {"email": email, "password": password, "tenant": "acme"},
            format="json",
        )

    for _ in range(settings.AUTH_LOCKOUT_ATTEMPTS):
        login("ada@example.com", "nope")
    locked = login("ada@example.com", "a long passphrase")
    unknown = login("nobody@example.com", "a long passphrase")
    assert locked.status_code == unknown.status_code == 401
    assert locked.data == unknown.data


# --- finding 3: locks are per method, escalate, and spare known devices -----------------
def test_wrong_pins_do_not_lock_email_sign_in(admin):
    member = add(admin, "both", email="both@example.com")
    member.set_password("a long passphrase")
    member.save()
    fail_until_locked("both")
    res = APIClient().post(
        "/api/auth/login",
        {"email": "both@example.com", "password": "a long passphrase", "tenant": "acme"},
        format="json",
    )
    assert res.status_code == 200


def test_locks_in_a_row_last_longer(admin):
    member = add(admin, "emp1")
    lengths = []
    for _ in range(3):
        fail_until_locked("emp1")
        member.refresh_from_db()
        lengths.append((member.pin_locked_until - timezone.now()).total_seconds())
        Member.objects.filter(pk=member.pk).update(pin_locked_until=timezone.now())
    base = settings.AUTH_LOCKOUT_SECONDS
    growth = settings.AUTH_LOCKOUT_GROWTH
    assert lengths[0] == pytest.approx(base, abs=5)
    assert lengths[1] == pytest.approx(base * growth, abs=5)
    assert lengths[2] == pytest.approx(base * growth**2, abs=5)


def test_signing_in_starts_the_escalation_over(admin):
    member = add(admin, "emp2")
    fail_until_locked("emp2")
    Member.objects.filter(pk=member.pk).update(pin_locked_until=timezone.now())
    assert pin_login("emp2", PIN).status_code == 200
    member.refresh_from_db()
    assert (member.pin_lockouts, member.pin_failed_logins, member.pin_locked_until) == (0, 0, None)


def test_a_stranger_can_not_lock_a_worker_out_of_their_own_device(admin):
    add(admin, "emp3")
    phone = APIClient()
    assert pin_login("emp3", PIN, phone).status_code == 200
    assert settings.AUTH_DEVICE_COOKIE_NAME in phone.cookies

    fail_until_locked("emp3")  # someone else, elsewhere
    assert pin_login("emp3", PIN).status_code == 401  # a new device stays locked out
    assert pin_login("emp3", PIN, phone).status_code == 200  # their phone does not


def test_a_known_device_has_its_own_lock(admin):
    add(admin, "emp4")
    kiosk = APIClient()
    assert pin_login("emp4", PIN, kiosk).status_code == 200
    fail_until_locked("emp4", kiosk)
    assert pin_login("emp4", PIN, kiosk).status_code == 401
    member = Member.objects.get(username="emp4")
    assert member.device_locked_until is not None
    assert member.pin_locked_until is None  # the stranger lock is untouched
    assert pin_login("emp4", PIN).status_code == 200


def test_a_device_token_only_vouches_for_members_who_used_it(admin):
    add(admin, "emp5")
    add(admin, "emp6")
    shared = APIClient()
    assert pin_login("emp5", PIN, shared).status_code == 200
    fail_until_locked("emp6")
    assert pin_login("emp6", PIN, shared).status_code == 401


def test_native_apps_get_and_send_the_device_token_in_the_body(admin):
    add(admin, "emp7")
    first = pin_login("emp7", PIN, client="mobile")
    token = first.data["device"]
    fail_until_locked("emp7")
    assert pin_login("emp7", PIN, client="mobile", device=token).status_code == 200
    fail_until_locked("emp7")
    assert pin_login("emp7", PIN, client="mobile", device="forged").status_code == 401


def test_admin_pin_reset_clears_every_lock(admin):
    member = add(admin, "emp8")
    fail_until_locked("emp8")
    res = admin.post(f"/api/members/{member.pk}/pin", {"pin": "390714"}, format="json")
    assert res.status_code == 200
    member.refresh_from_db()
    assert member.pin_locked_until is None and member.pin_lockouts == 0
    assert pin_login("emp8", "390714").status_code == 200


# --- finding 1: a budget for failed PINs across the whole tenant -------------------------
@pytest.fixture
def small_budget(settings):
    settings.AUTH_PIN_TENANT_FAILURES = 4
    return settings


def test_spraying_one_pin_across_usernames_pauses_pin_sign_in(admin, small_budget, acme):
    make_member(acme, "boss2", Role.TENANT_ADMIN)
    victim = add(admin, "victim")
    for name in ("a.one", "a.two", "victim", "a.three"):  # unknown names count too
        assert pin_login(name, "000001").status_code == 401

    paused = pin_login("victim", PIN)  # right PIN, unknown device
    assert paused.status_code == 429
    assert "paused" in paused.data["detail"]
    assert victim.pk  # nobody's lock was needed to stop the spray
    assert AuditEntry.objects.filter(tenant=acme, action="auth.pin.paused").count() == 1
    # One email per admin (each counts against the mail host's limit on its own).
    assert sorted(m.to[0] for m in mail.outbox) == ["boss2@example.com", "boss@example.com"]

    pin_login("a.four", "000001")
    assert AuditEntry.objects.filter(tenant=acme, action="auth.pin.paused").count() == 1
    assert len(mail.outbox) == 2  # one alert per window


def test_the_pause_spares_known_devices_and_other_tenants(admin, small_budget, lakewood):
    add(admin, "regular")
    kiosk = APIClient()
    assert pin_login("regular", PIN, kiosk).status_code == 200
    for n in range(4):
        pin_login(f"guess{n}", "000001")
    assert pin_login("regular", PIN).status_code == 429
    assert pin_login("regular", PIN, kiosk).status_code == 200
    other = APIClient().post(
        "/api/auth/pin", {"username": "x", "pin": PIN, "tenant": "lakewood"}, format="json"
    )
    assert other.status_code == 401  # not paused there


def test_the_pause_ends_when_the_window_passes(admin, small_budget):
    add(admin, "later")
    for n in range(4):
        pin_login(f"guess{n}", "000001")
    assert pin_login("later", PIN).status_code == 429
    old = timezone.now() - timedelta(seconds=settings.AUTH_PIN_TENANT_WINDOW + 1)
    PinFailure.objects.update(created_at=old)
    assert pin_login("later", PIN).status_code == 200
    pin_login("guess9", "000001")  # the next failure prunes rows past the window
    assert PinFailure.objects.count() == 1


def test_new_pins_are_six_digits(admin):
    res = admin.post("/api/members/pin", {"displayName": "Jo Smith"}, format="json")
    assert len(res.data["pin"]) == 6 and res.data["pin"].isdigit()


def test_four_digit_pins_set_before_still_sign_in(admin):
    member = add(admin, "veteran")
    member.set_pin("4826")
    member.save()
    assert pin_login("veteran", "4826").status_code == 200


# --- finding 5: CORS trusts app subdomains, not content or static hosts ------------------
@pytest.mark.parametrize(
    ("origin", "allowed"),
    [
        ("https://acme.soteriaforge.com", True),
        ("https://app.soteriaforge.com", True),
        ("https://soteriaforge.com", True),
        ("https://content.soteriaforge.com", False),
        ("https://static.soteriaforge.com", False),
        ("https://assets.soteriaforge.com", False),
        ("https://content-co.soteriaforge.com", True),
        ("https://evil.example.com", False),
    ],
)
def test_cors_trusts_only_app_hosts(origin, allowed):
    res = Client().options(
        "/api/auth/refresh",
        HTTP_ORIGIN=origin,
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
    )
    assert (res.headers.get("Access-Control-Allow-Origin") == origin) is allowed


def test_cors_preflight_allows_every_header_the_web_apps_send():
    """The learner app sends these cross-origin to api.<domain>. A header missing from
    CORS_ALLOW_HEADERS fails the browser's preflight, so the request is never sent:
    that is how "Submit quiz" broke on the web when Idempotency-Key was added."""
    for header in ("idempotency-key", "x-forge-tenant", "x-forge-client", "authorization"):
        res = Client().options(
            "/api/lessons/00000000-0000-0000-0000-000000000000/attempts",
            HTTP_ORIGIN="https://acme.soteriaforge.com",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS=f"content-type,{header}",
        )
        allowed = res.headers.get("Access-Control-Allow-Headers", "").lower()
        assert header in allowed, header


# --- admin screens --------------------------------------------------------------------
def test_pin_results_say_where_to_sign_in_and_the_list_flags_locks(admin):
    res = admin.post(
        "/api/members/pin", {"displayName": "Jo", "username": "jo.w", "pin": PIN}, format="json"
    )
    assert res.data["signInUrl"].endswith("acme.soteriaforge.com/login?mode=pin")
    listed = {m["username"]: m for m in admin.get("/api/members").data}
    assert listed["jo.w"]["pinLocked"] is False
    fail_until_locked("jo.w")
    listed = {m["username"]: m for m in admin.get("/api/members").data}
    assert listed["jo.w"]["pinLocked"] is True
    member = Member.objects.get(username="jo.w")
    reset = admin.post(f"/api/members/{member.pk}/pin", {}, format="json")
    assert reset.data["member"]["pinLocked"] is False
    assert reset.data["signInUrl"].endswith("/login?mode=pin")
