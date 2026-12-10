"""HR feeds: CSV import and SCIM 2.0 provisioning (Entra ID / Okta)."""

import pytest
from django.core import mail

from apps.accounts.models import Member, Role
from apps.audit.models import AuditEntry
from apps.identity.models import DirectoryProfile, DirectorySettings, ScimToken
from apps.learning.models import Course, Enrollment, PublishStatus
from apps.workforce.models import EmployeeProfile, Position, PositionRequirement
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def org(acme):
    acme.modules = [*acme.modules, "training_matrix"]
    acme.save()
    boss = make_member(acme, "boss", Role.TENANT_ADMIN)
    forklift = Position.objects.create(tenant=acme, name="Forklift Operator", code="FLO")
    picker = Position.objects.create(tenant=acme, name="Picker")
    course = Course.objects.create(
        tenant=acme, title="Forklift safety", status=PublishStatus.PUBLISHED
    )
    PositionRequirement.objects.create(tenant=acme, position=forklift, course=course)
    return {
        "tenant": acme,
        "boss": boss,
        "admin": client_for(sign_in("boss"), tenant="acme"),
        "forklift": forklift,
        "picker": picker,
        "course": course,
    }


CSV = """Employee ID,Work Email,First Name,Last Name,Position,Supervisor,Hire Date,Department,Status
10007,maria.lopez@acme.com,Maria,Lopez,,,2020-03-01,Warehouse,Active
10042,jordan.reyes@acme.com,Jordan,Reyes,Forklift Operator,10007,2026-01-12,Warehouse,Active
10043,,Sam,Patel,FLO;Picker,maria.lopez@acme.com,01/02/2026,Warehouse,Active
10044,bad-email,Bad,Row,,,,,
10045,,Lee,Okafor,Astronaut,,,,Active
"""


def run(admin, text=CSV, **flags):
    return admin.post(
        "/api/identity/import", {"csv": text, "dryRun": False, **flags}, format="json"
    )


# --- CSV import ----------------------------------------------------------------------
def test_preview_changes_nothing(org):
    res = org["admin"].post("/api/identity/import", {"csv": CSV}, format="json")
    assert res.status_code == 200, res.data
    assert res.data["dryRun"] is True
    assert res.data["created"] == 4 and res.data["errors"] == 1
    assert all(r["pin"] == "" for r in res.data["rows"])
    assert not Member.objects.filter(email="jordan.reyes@acme.com").exists()
    assert AuditEntry.objects.filter(action="directory.csv.previewed").count() == 0  # rolled back


def test_import_creates_people_positions_supervisors_and_training(org):
    res = run(org["admin"], sendInvites=True)
    assert res.status_code == 200, res.data
    rows = {r["row"]: r for r in res.data["rows"]}
    assert rows[2]["action"] == rows[3]["action"] == rows[4]["action"] == "created"
    assert rows[5]["action"] == "error" and "email" in rows[5]["errors"][0]
    assert rows[6]["action"] == "created"
    assert "Astronaut" in rows[6]["warnings"][0]

    jordan = Member.objects.get(email="jordan.reyes@acme.com")
    maria = Member.objects.get(email="maria.lopez@acme.com")
    assert jordan.status == Member.Status.INVITED and jordan.display_name == "Jordan Reyes"
    assert jordan.directory.employee_number == "10042"
    assert jordan.directory.source == DirectoryProfile.Source.CSV
    assert EmployeeProfile.objects.get(member=jordan).supervisor_id == maria.pk
    assert Enrollment.objects.filter(member=jordan, course=org["course"]).exists()

    # No email: a PIN member, username from the employee number, PIN shown once.
    sam = Member.objects.get(username="10043")
    assert sam.status == Member.Status.ACTIVE and sam.check_pin(rows[4]["pin"])
    assert EmployeeProfile.objects.get(member=sam).supervisor_id == maria.pk
    from apps.workforce.models import PositionAssignment

    assert set(
        PositionAssignment.objects.filter(member=sam).values_list("position__name", flat=True)
    ) == {"Forklift Operator", "Picker"}
    # Invite emails went to the people with email.
    assert {m.to[0] for m in mail.outbox} == {"maria.lopez@acme.com", "jordan.reyes@acme.com"}
    assert AuditEntry.objects.filter(action="directory.csv.imported").exists()


def test_reimport_updates_by_employee_id_and_switches_off_leavers(org):
    run(org["admin"])
    second = """employee_id,email,first_name,last_name,status
10042,jordan.r@acme.com,Jordan,Reyes-Smith,active
10043,,Sam,Patel,terminated
"""
    res = run(org["admin"], second, deactivateMissing=True)
    assert res.status_code == 200, res.data
    jordan = Member.objects.get(directory__employee_number="10042")
    assert jordan.email == "jordan.r@acme.com" and jordan.display_name == "Jordan Reyes-Smith"
    assert Member.objects.get(username="10043").status == Member.Status.DEACTIVATED
    # Maria and Lee weren't in the file: switched off (their records stay).
    assert Member.objects.get(email="maria.lopez@acme.com").status == "deactivated"
    assert res.data["deactivated"] >= 3
    # The admin running the import is never switched off.
    assert Member.objects.get(pk=org["boss"].pk).status == "active"


def test_import_needs_an_id_column_and_tenant_admin(org, acme):
    bad = run(org["admin"], "first_name,last_name\nA,B\n")
    assert bad.status_code == 400
    make_member(acme, "learner")
    learner = client_for(sign_in("learner"), tenant="acme")
    assert learner.post("/api/identity/import", {"csv": CSV}, format="json").status_code == 403


def test_template_downloads(org):
    res = org["admin"].get("/api/identity/import/template")
    assert res.status_code == 200 and b"employee_id" in res.content


def test_import_cant_change_the_admins_own_role(org):
    res = run(org["admin"], "email,forge_role,status\nboss@example.com,learner,inactive\n")
    assert res.status_code == 200
    boss = Member.objects.get(pk=org["boss"].pk)
    assert boss.role == Role.TENANT_ADMIN and boss.status == "active"


# --- SCIM ----------------------------------------------------------------------------
@pytest.fixture
def scim(org):
    res = org["admin"].post("/api/identity/scim-tokens", {"label": "Entra"}, format="json")
    assert res.status_code == 201, res.data
    token = res.data["token"]
    assert ScimToken.objects.get().token_hash != token
    client = client_for()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


ENTRA_USER = {
    "schemas": [
        "urn:ietf:params:scim:schemas:core:2.0:User",
        "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User",
    ],
    "externalId": "entra-object-1",
    "userName": "Pat.Rivera@acme.com",
    "active": True,
    "displayName": "Pat Rivera",
    "title": "Forklift Operator",
    "emails": [{"primary": True, "type": "work", "value": "pat.rivera@acme.com"}],
    "name": {"givenName": "Pat", "familyName": "Rivera"},
    "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": {
        "employeeNumber": "20001",
        "department": "Shipping",
    },
}


def post_user(scim, body=ENTRA_USER):
    return scim.post("/api/scim/v2/Users", body, format="json")


def test_scim_needs_a_valid_token(org):
    assert client_for().get("/api/scim/v2/Users").status_code == 401
    member_token = client_for(sign_in("boss"))
    assert member_token.get("/api/scim/v2/Users").status_code == 401


def test_scim_creates_a_user_with_their_position_and_training(scim, org):
    res = post_user(scim)
    assert res.status_code == 201, res.data
    assert res.data["userName"] == "pat.rivera@acme.com"
    assert res.data["externalId"] == "entra-object-1"
    member = Member.objects.get(email="pat.rivera@acme.com")
    assert member.status == Member.Status.INVITED and member.role == Role.LEARNER
    assert member.directory.department == "Shipping"
    assert Enrollment.objects.filter(member=member, course=org["course"]).exists()
    assert post_user(scim).status_code == 409


def test_scim_filter_get_patch_and_delete_like_entra(scim, org):
    user_id = post_user(scim).data["id"]
    found = scim.get("/api/scim/v2/Users", {"filter": 'userName eq "pat.rivera@acme.com"'})
    assert found.data["totalResults"] == 1 and found.data["Resources"][0]["id"] == user_id
    by_external = scim.get("/api/scim/v2/Users", {"filter": 'externalId eq "entra-object-1"'})
    assert by_external.data["totalResults"] == 1
    none = scim.get("/api/scim/v2/Users", {"filter": 'userName eq "nobody@acme.com"'})
    assert none.data["totalResults"] == 0

    manager = make_member(org["tenant"], "mgr")
    patch = {
        "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
        "Operations": [
            {"op": "Replace", "path": "displayName", "value": "Pat R."},
            {
                "op": "Add",
                "path": "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User:manager",
                "value": str(manager.pk),
            },
            {"op": "Replace", "path": "active", "value": "False"},  # Entra sends a string
        ],
    }
    res = scim.patch(f"/api/scim/v2/Users/{user_id}", patch, format="json")
    assert res.status_code == 200, res.data
    assert res.data["active"] is False and res.data["displayName"] == "Pat R."
    assert res.data["urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"]["manager"][
        "value"
    ] == str(manager.pk)
    assert Member.objects.get(pk=user_id).status == Member.Status.DEACTIVATED

    # Email change at the company: same person, new address.
    res = scim.patch(
        f"/api/scim/v2/Users/{user_id}",
        {"Operations": [{"op": "replace", "value": {"userName": "pat@acme.com", "active": True}}]},
        format="json",
    )
    assert res.status_code == 200, res.data
    member = Member.objects.get(pk=user_id)
    assert member.email == "pat@acme.com" and member.status == Member.Status.INVITED
    assert Member.objects.filter(tenant=org["tenant"], email__icontains="pat").count() == 1

    assert scim.delete(f"/api/scim/v2/Users/{user_id}").status_code == 204
    assert scim.get(f"/api/scim/v2/Users/{user_id}").status_code == 404
    assert Member.objects.get(pk=user_id).status == Member.Status.DEACTIVATED  # record kept


def test_scim_put_replaces_fields(scim):
    user_id = post_user(scim).data["id"]
    body = {**ENTRA_USER, "displayName": "Patricia Rivera", "title": "Picker"}
    res = scim.put(f"/api/scim/v2/Users/{user_id}", body, format="json")
    assert res.status_code == 200, res.data
    assert res.data["displayName"] == "Patricia Rivera" and res.data["title"] == "Picker"


def test_scim_user_without_email_gets_a_pin_account(scim):
    body = {"userName": "E30001", "active": True, "name": {"givenName": "Ana", "familyName": "B"}}
    res = post_user(scim, body)
    assert res.status_code == 201, res.data
    member = Member.objects.get(username="e30001")
    assert member.email == "" and member.pin and member.status == Member.Status.ACTIVE


def test_scim_sees_only_its_tenant_and_revoked_tokens_stop_working(scim, org, lakewood):
    make_member(lakewood, "stranger")
    listed = scim.get("/api/scim/v2/Users")
    emails = {u["userName"] for u in listed.data["Resources"]}
    assert "stranger@example.com" not in emails and "boss@example.com" in emails
    stranger = Member.objects.get(email="stranger@example.com")
    assert scim.get(f"/api/scim/v2/Users/{stranger.pk}").status_code == 404

    token = ScimToken.objects.get()
    assert org["admin"].delete(f"/api/identity/scim-tokens/{token.pk}").status_code == 204
    assert scim.get("/api/scim/v2/Users").status_code == 401


def test_scim_discovery_endpoints(scim):
    assert scim.get("/api/scim/v2/ServiceProviderConfig").data["patch"]["supported"]
    assert scim.get("/api/scim/v2/ResourceTypes").data["totalResults"] == 1
    assert scim.get("/api/scim/v2/Schemas").data["totalResults"] == 2
    assert scim.get("/api/scim/v2/Groups").data["totalResults"] == 0


def test_scim_invites_only_when_switched_on(scim, org):
    post_user(scim)
    assert mail.outbox == []
    DirectorySettings.objects.create(tenant=org["tenant"], scim_send_invites=True)
    post_user(
        scim,
        {
            **ENTRA_USER,
            "userName": "new@acme.com",
            "emails": [],
            "externalId": "2",
            "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": {},
        },
    )
    assert [m.to[0] for m in mail.outbox] == ["new@acme.com"]
