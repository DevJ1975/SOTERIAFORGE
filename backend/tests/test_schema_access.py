"""Who may read the OpenAPI schema on a live server (forge/urls.py)."""

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import Member, Role
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db


def test_strangers_and_tenant_staff_cant_read_the_schema(lakewood):
    assert APIClient().get("/api/schema").status_code == 401
    make_member(lakewood, "boss", Role.TENANT_ADMIN)
    staff = client_for(sign_in("boss"), tenant="lakewood")
    assert staff.get("/api/schema").status_code == 403


def test_superadmins_can(settings):
    settings.MFA_ENFORCED = False
    Member.objects.create(tenant=None, email="root@example.com", role=Role.SUPERADMIN)
    response = client_for(sign_in("root")).get("/api/schema")
    assert response.status_code == 200
