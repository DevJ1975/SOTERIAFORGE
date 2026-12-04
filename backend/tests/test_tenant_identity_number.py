"""The 6-digit Tenant ID that connects the desktop course builder to an organization."""

import pytest
from django.db import IntegrityError
from rest_framework.test import APIClient

from apps.accounts.models import Member, Role
from apps.tenants.library import LIBRARY_TENANT_ID
from apps.tenants.models import Tenant, normalize_identity_number
from conftest import client_for, make_member, sign_in


def lookup(number, address="203.0.113.7"):
    return APIClient().get("/api/tenant/lookup", {"number": number}, HTTP_X_FORWARDED_FOR=address)


def test_every_new_tenant_gets_a_six_digit_number(lakewood, acme):
    numbers = {lakewood.identity_number, acme.identity_number}
    assert len(numbers) == 2
    for number in numbers:
        assert len(number) == 6 and number.isdigit() and number[0] != "0"


def test_number_never_changes_on_save(acme):
    before = acme.identity_number
    acme.name = "Acme Corp"
    acme.save()
    acme.refresh_from_db()
    assert acme.identity_number == before


def test_numbers_are_unique(acme, lakewood):
    lakewood.identity_number = acme.identity_number
    with pytest.raises(IntegrityError):
        lakewood.save()


def test_library_tenant_has_no_number(db):
    library = Tenant.objects.get(pk=LIBRARY_TENANT_ID)
    assert library.identity_number is None


def test_migration_numbered_the_public_tenant(db):
    academy = Tenant.objects.get(pk="academy")
    assert academy.identity_number and len(academy.identity_number) == 6


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("482917", "482917"),
        ("482 917", "482917"),
        ("482-917", "482917"),
        (" 482917 ", "482917"),
        ("082917", None),
        ("48291", None),
        ("4829170", None),
        ("48a917", None),
        ("", None),
    ],
)
def test_typed_numbers_are_normalized(typed, expected):
    assert normalize_identity_number(typed) == expected


def test_lookup_returns_name_and_branding_only(acme):
    acme.branding = {"logoUrl": "https://cdn.example/acme.svg"}
    acme.save()
    number = acme.identity_number
    res = lookup(f"{number[:3]} {number[3:]}")
    assert res.status_code == 200
    assert res.data == {
        "id": "acme",
        "identityNumber": number,
        "name": "Acme",
        "branding": {"logoUrl": "https://cdn.example/acme.svg"},
    }
    assert res["Cache-Control"] == "no-store"


def test_lookup_hides_unknown_malformed_and_inactive_alike(acme):
    paused = Tenant.objects.create(id="paused", name="Paused", status=Tenant.Status.SUSPENDED)
    unused = next(
        str(n)
        for n in range(100000, 100100)
        if not Tenant.objects.filter(identity_number=str(n)).exists()
    )
    for number in (unused, "12", "abcdef", "", paused.identity_number):
        res = lookup(number)
        assert res.status_code == 404
        assert res.data["detail"] == "No organization has that Tenant ID."


def test_lookup_is_rate_limited_per_client_address(acme, monkeypatch):
    from apps.accounts.throttles import TenantLookupThrottle

    monkeypatch.setattr(TenantLookupThrottle, "THROTTLE_RATES", {"tenant_lookup": "3/min"})
    # Walking the numbers from one address, with a fresh spoofed first hop each time.
    codes = [
        lookup(str(100000 + n), address=f"10.9.9.{n}, 203.0.113.7").status_code for n in range(4)
    ]
    assert codes[3] == 429
    assert lookup(acme.identity_number, address="203.0.113.8").status_code == 200


def test_tenant_admin_sees_the_number_in_me(acme):
    make_member(acme, "boss", role=Role.TENANT_ADMIN)
    me = client_for(sign_in("boss"), tenant="acme").get("/api/me")
    assert me.status_code == 200
    assert me.data["tenant"]["identityNumber"] == acme.identity_number


def test_superadmin_tenant_list_shows_numbers(acme, lakewood):
    Member.objects.create(email="root@example.com", role=Role.SUPERADMIN)
    root = client_for(sign_in("root"))
    rows = {row["id"]: row for row in root.get("/api/tenants").data}
    assert rows["acme"]["identityNumber"] == acme.identity_number
    assert rows["lakewood"]["identityNumber"] == lakewood.identity_number

    created = root.post("/api/tenants", {"id": "northwind", "name": "Northwind"}, format="json")
    assert created.status_code == 201, created.data
    assert len(created.data["identityNumber"]) == 6
