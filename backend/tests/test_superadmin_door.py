"""The private superadmin sign-in page (apps/accounts/door.py).

The key only shows the form; signing in still needs a platform superadmin's password
and authenticator code. Every attempt is audited and the page is tightly rate limited.
"""

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from apps.accounts.models import Member, Role
from apps.audit.models import AuditEntry
from conftest import make_member
from tests.test_mfa import enrol, now_code

pytestmark = pytest.mark.django_db

KEY = "k" * 40
PASSWORD = "platform master passphrase"
door = override_settings(SUPERADMIN_DOOR_KEY=KEY)


@pytest.fixture
def root():
    member = Member.objects.create(tenant=None, email="root@example.com", role=Role.SUPERADMIN)
    member.set_password(PASSWORD)
    member.save()
    return member


def check(key, client=None):
    return (client or APIClient()).post("/api/auth/door/check", {"key": key}, format="json")


def login(key=KEY, email="root@example.com", password=PASSWORD, client=None):
    return (client or APIClient()).post(
        "/api/auth/door/login",
        {"key": key, "email": email, "password": password},
        format="json",
    )


def actions():
    return list(
        AuditEntry.objects.filter(action__startswith="auth.door").values_list("action", flat=True)
    )


@door
def test_right_key_shows_the_form_wrong_key_is_a_404():
    assert check(KEY).status_code == 204
    assert check("nope").status_code == 404
    assert actions() == ["auth.door.denied"]


@override_settings(SUPERADMIN_DOOR_KEY="")
def test_off_when_no_key_is_set(root):
    assert check("").status_code == 404
    assert login(key="").status_code == 404


@override_settings(SUPERADMIN_DOOR_KEY="short")
def test_off_when_the_key_is_too_short(root):
    assert check("short").status_code == 404


@door
def test_superadmin_signs_in_and_it_is_audited(root):
    res = login()
    assert res.status_code == 200, res.content
    assert res.data["access"]
    entry = AuditEntry.objects.get(action="auth.door.used")
    assert entry.actor_id == root.id


@door
def test_key_alone_grants_nothing(root):
    res = login(password="wrong password")
    assert res.status_code == 401
    assert "access" not in res.data
    assert actions() == ["auth.door.failed"]


@door
def test_wrong_key_with_right_password_is_a_404(root):
    assert login(key="x" * 40).status_code == 404
    assert actions() == ["auth.door.denied"]


@door
def test_tenant_staff_cannot_use_it(acme):
    admin = make_member(acme, "boss", role=Role.TENANT_ADMIN)
    admin.set_password(PASSWORD)
    admin.save()
    res = login(email=admin.email)
    assert res.status_code == 401
    assert "auth.door.used" not in actions()


@door
@override_settings(MFA_ENFORCED=True)
def test_superadmin_with_an_authenticator_still_needs_the_code(root):
    secret, _codes = enrol(root)
    client = APIClient()
    res = login(client=client)
    assert res.status_code == 200
    assert res.data["mfaRequired"] is True
    assert "access" not in res.data
    done = client.post(
        "/api/auth/mfa/verify",
        {"challenge": res.data["challenge"], "code": now_code(secret)},
        format="json",
    )
    assert done.status_code == 200, done.content
    assert done.data["access"]


@door
def test_rate_limited_per_ip(root):
    client = APIClient()
    codes = [check("nope", client).status_code for _ in range(11)]
    assert codes[:10] == [404] * 10
    assert codes[10] == 429
    assert check(KEY, client).status_code == 429
