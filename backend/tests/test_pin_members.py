"""Field employees without email: tenant admins add them with a username + 4-digit PIN."""

import pytest
from django.conf import settings
from rest_framework.test import APIClient

from apps.accounts.models import Member, Role, pin_problem
from apps.audit.models import AuditEntry
from conftest import client_for, make_member, sign_in


@pytest.fixture
def admin(acme):
    make_member(acme, "boss", Role.TENANT_ADMIN)
    return client_for(sign_in("boss"), tenant="acme")


def pin_login(username, pin, tenant="acme"):
    return APIClient().post(
        "/api/auth/pin", {"username": username, "pin": pin, "tenant": tenant}, format="json"
    )


def add(admin, **body):
    return admin.post("/api/members/pin", {"displayName": "Jordan Reyes", **body}, format="json")


def test_admin_adds_a_learner_without_email_and_they_sign_in_with_the_pin(admin):
    res = add(admin, username="E1042", pin="482613")
    assert res.status_code == 201, res.data
    assert res["Cache-Control"] == "no-store"
    assert res.data["pin"] == "482613"
    member = res.data["member"]
    assert member["email"] == "" and member["username"] == "e1042" and member["hasPin"]
    assert member["role"] == "learner" and member["status"] == "active"
    stored = Member.objects.get(pk=member["id"])
    assert stored.pin != "482613"  # hashed

    login = pin_login("E1042", "482613")
    assert login.status_code == 200, login.data
    me = client_for(login.data["access"], tenant="acme").get("/api/me")
    assert me.data["member"]["username"] == "e1042"
    assert AuditEntry.objects.filter(action="auth.login", target_id=str(stored.pk)).exists()


def test_username_and_pin_are_generated_when_left_out(admin):
    res = add(admin)
    assert res.status_code == 201
    assert res.data["member"]["username"] == "jordan.reyes"
    assert pin_problem(res.data["pin"]) is None
    again = add(admin)
    assert again.data["member"]["username"] == "jordan.reyes2"


@pytest.mark.parametrize(
    "pin",
    [
        "1234",
        "12345",
        "1234567",
        "abcdef",
        "111111",
        "123456",
        "987654",
        "121212",
        "123123",
        "159753",
    ],
)
def test_weak_or_malformed_pins_are_refused(admin, pin):
    res = add(admin, pin=pin)
    assert res.status_code == 400 and "pin" in res.data


def test_usernames_are_unique_per_tenant_only(admin, lakewood):
    assert add(admin, username="crew1").status_code == 201
    assert add(admin, username="CREW1").status_code == 400
    Member.objects.create(tenant=lakewood, username="crew1", role=Role.LEARNER)


def test_only_tenant_admins_add_pin_members(acme):
    make_member(acme, "teach", Role.INSTRUCTOR)
    res = client_for(sign_in("teach"), tenant="acme").post(
        "/api/members/pin", {"displayName": "X"}, format="json"
    )
    assert res.status_code == 403


def test_wrong_pins_lock_the_account(admin):
    add(admin, username="emp7", pin="258047")
    for _ in range(settings.AUTH_LOCKOUT_ATTEMPTS):
        assert pin_login("emp7", "000001").status_code == 401
    # Even the right PIN is refused while locked out, with the same answer as a wrong
    # one, so the lock doesn't reveal that the username exists.
    assert pin_login("emp7", "258047").status_code == 401
    assert Member.objects.get(username="emp7").pin_locked_until is not None


def test_pin_sign_in_needs_the_right_tenant(admin, lakewood):
    add(admin, username="emp8", pin="258047")
    assert pin_login("emp8", "258047", tenant="lakewood").status_code == 401
    assert pin_login("emp8", "258047", tenant="").status_code == 401


def test_staff_can_not_sign_in_with_a_pin(admin, acme):
    res = add(admin, username="emp9", pin="258047")
    member = Member.objects.get(pk=res.data["member"]["id"])
    member.role = Role.INSTRUCTOR
    member.save()
    assert pin_login("emp9", "258047").status_code == 401


def test_pin_only_members_can_not_be_made_staff(admin):
    res = add(admin)
    role = admin.patch(
        f"/api/members/{res.data['member']['id']}/role", {"role": "instructor"}, format="json"
    )
    assert role.status_code == 400


def test_reset_pin_ends_existing_sessions(admin):
    res = add(admin, username="emp10", pin="258047")
    access = pin_login("emp10", "258047").data["access"]
    assert client_for(access, tenant="acme").get("/api/me").status_code == 200

    reset = admin.post(f"/api/members/{res.data['member']['id']}/pin", {}, format="json")
    assert reset.status_code == 200 and reset.data["pin"] != "258047"
    assert client_for(access, tenant="acme").get("/api/me").status_code in (401, 403)
    assert pin_login("emp10", "258047").status_code == 401
    assert pin_login("emp10", reset.data["pin"]).status_code == 200


def test_admin_can_give_an_email_learner_a_pin_too(admin, acme):
    learner = make_member(acme, "ada")
    res = admin.post(f"/api/members/{learner.pk}/pin", {"pin": "390714"}, format="json")
    assert res.status_code == 200
    assert res.data["member"]["username"] == "ada"  # from their name / email
    assert pin_login("ada", "390714").status_code == 200
    off = admin.delete(f"/api/members/{learner.pk}/pin")
    assert off.status_code == 200 and not off.data["hasPin"]
    assert pin_login("ada", "390714").status_code == 401


def test_deactivated_pin_members_can_not_sign_in(admin):
    res = add(admin, username="emp11", pin="258047")
    admin.patch(
        f"/api/members/{res.data['member']['id']}/status",
        {"status": "deactivated"},
        format="json",
    )
    assert pin_login("emp11", "258047").status_code == 401
    # ...and reactivation works without a password, since they have a PIN.
    again = admin.patch(
        f"/api/members/{res.data['member']['id']}/status", {"status": "active"}, format="json"
    )
    assert again.status_code == 200
    assert pin_login("emp11", "258047").status_code == 200


def test_member_list_shows_username_and_pin_flag_never_the_pin(admin):
    add(admin, username="emp12", pin="258047")
    rows = admin.get("/api/members").data
    row = next(r for r in (rows["results"] if isinstance(rows, dict) else rows) if r["username"])
    assert row["hasPin"] is True and "pin" not in row


def test_pin_sign_in_is_rate_limited_per_client_address(admin, monkeypatch):
    from apps.accounts.throttles import PinLoginThrottle

    monkeypatch.setattr(PinLoginThrottle, "THROTTLE_RATES", {"pin_login": "3/min"})

    def attempt(spoofed):
        # The client sets the first entry; Railway's edge appends the real address.
        return APIClient().post(
            "/api/auth/pin",
            {"username": f"user{spoofed}", "pin": "482613", "tenant": "acme"},
            format="json",
            HTTP_X_FORWARDED_FOR=f"10.9.9.{spoofed}, 203.0.113.7",
        )

    # Spraying one PIN across usernames, with a fresh spoofed address each time.
    assert [attempt(n).status_code for n in range(3)] == [401, 401, 401]
    assert attempt(3).status_code == 429
    other = APIClient().post(
        "/api/auth/pin",
        {"username": "user9", "pin": "482613", "tenant": "acme"},
        format="json",
        HTTP_X_FORWARDED_FOR="203.0.113.8",
    )
    assert other.status_code == 401  # another client still gets through
