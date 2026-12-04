"""Tenant setup: a superadmin provisions a tenant, invites its admin and picks its modules."""

import pytest

from apps.accounts.models import Member, Role
from apps.tenants.models import Tenant
from apps.tenants.modules import MODULE_KEYS
from conftest import client_for, make_member, sign_in


@pytest.fixture
def root(db):
    Member.objects.create(email="root@example.com", role=Role.SUPERADMIN)
    return client_for(sign_in("root"))


def test_catalog_lists_every_module(root):
    res = root.get("/api/tenant-modules")
    assert res.status_code == 200
    keys = [m["key"] for m in res.data]
    assert keys == list(MODULE_KEYS)
    assert next(m for m in res.data if m["key"] == "courses")["required"] is True


def test_provision_with_admin_and_chosen_modules(root):
    res = root.post(
        "/api/tenants",
        {
            "id": "northwind",
            "name": "Northwind Builders",
            "adminEmail": "pat@northwind.example",
            "adminName": "Pat Lee",
            "modules": ["virtual_classroom"],
        },
        format="json",
    )
    assert res.status_code == 201, res.data
    # Courses are always on.
    assert res.data["modules"] == ["courses", "virtual_classroom"]
    assert "accept-invite?token=" in res.data["inviteLink"]
    admin = Member.objects.get(tenant_id="northwind", email="pat@northwind.example")
    assert admin.role == Role.TENANT_ADMIN and admin.display_name == "Pat Lee"


def test_provision_without_modules_switches_everything_on(root):
    res = root.post("/api/tenants", {"id": "allin", "name": "All In"}, format="json")
    assert res.data["modules"] == list(MODULE_KEYS)


def test_unknown_modules_are_refused(root):
    res = root.post(
        "/api/tenants", {"id": "bad", "name": "Bad", "modules": ["teleport"]}, format="json"
    )
    assert res.status_code == 400


def test_academy_id_is_reserved(root):
    res = root.post("/api/tenants", {"id": "academy", "name": "Mine"}, format="json")
    assert res.status_code == 400


def test_modules_change_later_and_switched_off_apis_are_refused(root, acme):
    make_member(acme, "ada")
    learner = client_for(sign_in("ada"), tenant="acme")
    assert learner.get("/api/engage/classrooms").status_code == 200

    res = root.patch("/api/tenants/acme", {"modules": ["courses"]}, format="json")
    assert res.status_code == 200 and res.data["modules"] == ["courses"]

    blocked = learner.get("/api/engage/classrooms")
    assert blocked.status_code == 403
    assert "Virtual classroom" in str(blocked.data["detail"])
    assert learner.get("/api/arcade/games").status_code == 403
    assert learner.get("/api/enrollments/me").status_code == 200  # core stays on

    me = learner.get("/api/me")
    assert me.data["tenant"]["modules"] == ["courses"]

    root.patch("/api/tenants/acme", {"modules": ["virtual_classroom"]}, format="json")
    assert learner.get("/api/engage/classrooms").status_code == 200


def test_the_academy_can_not_be_suspended(root):
    res = root.patch("/api/tenants/academy", {"status": "suspended"}, format="json")
    assert res.status_code == 400
    assert Tenant.objects.get(pk="academy").status == "active"
