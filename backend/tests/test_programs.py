"""Public programs (OSHA 10/30, webinars): scheduled by superadmins outside any customer
tenant, signed up for from the landing page by individuals or companies."""

from datetime import date, timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Member, Role
from apps.engage.models import Classroom
from apps.gamification.models import CrewMembership
from apps.learning.models import Course, Enrollment
from apps.programs.models import Program, Registration, Seat
from apps.tenants import rls
from conftest import client_for, make_member, sign_in

PASSWORD = "correct horse battery staple"


@pytest.fixture
def root(db):
    Member.objects.create(email="root@example.com", role=Role.SUPERADMIN)
    return client_for(sign_in("root"))


@pytest.fixture
def course(db):
    return Course.objects.create(tenant_id="academy", title="Focus Four", status="published")


@pytest.fixture
def program(root, course):
    res = root.post(
        "/api/programs/admin/programs",
        {
            "slug": "osha-10-test",
            "title": "OSHA 10 Test",
            "kind": "course",
            "hours": 10,
            "priceCents": 8900,
            "status": "published",
            "courseIds": [str(course.pk)],
        },
        format="json",
    )
    assert res.status_code == 201, res.data
    return res.data


@pytest.fixture
def offering(root, program):
    start = timezone.localdate() + timedelta(days=7)
    res = root.post(
        f"/api/programs/admin/programs/{program['id']}/offerings",
        {"name": "March cohort", "startsOn": str(start), "capacity": 5},
        format="json",
    )
    assert res.status_code == 201, res.data
    live = root.post(
        f"/api/programs/admin/offerings/{res.data['id']}/live-classes",
        {
            "title": "Day 1: Intro to OSHA",
            "startsAt": f"{start}T14:00:00Z",
            "durationMinutes": 240,
        },
        format="json",
    )
    assert live.status_code == 201, live.data
    return res.data


def public_register(offering_id, **body):
    data = {
        "kind": "individual",
        "displayName": "Sam Rivera",
        "email": "sam@example.com",
        "password": PASSWORD,
        **body,
    }
    return APIClient().post(f"/api/public/offerings/{offering_id}/register", data, format="json")


def academy_client(email):
    res = APIClient().post(
        "/api/auth/login",
        {"email": email, "password": PASSWORD, "tenant": "academy"},
        format="json",
    )
    assert res.status_code == 200, res.data
    return client_for(res.data["access"], tenant="academy")


def test_seed_programs_exist_as_drafts(db):
    slugs = set(Program.objects.filter(tenant_id="academy").values_list("slug", flat=True))
    assert {"osha-10-construction", "osha-30-construction"} <= slugs


def test_landing_page_lists_published_programs_with_modules_and_schedule(offering):
    res = APIClient().get("/api/public/programs")
    assert res.status_code == 200
    item = next(p for p in res.data if p["slug"] == "osha-10-test")
    assert item["priceCents"] == 8900
    assert [m["title"] for m in item["modules"]] == ["Focus Four"]
    (cohort,) = item["offerings"]
    assert cohort["registrationOpen"] and cohort["seatsLeft"] == 5
    assert cohort["liveClasses"][0]["title"] == "Day 1: Intro to OSHA"
    # Drafts stay hidden.
    assert "osha-30-construction" not in {p["slug"] for p in res.data}
    assert APIClient().get("/api/public/programs/osha-30-construction").status_code == 404


def test_individual_signs_up_and_lands_in_the_cohort(offering, course):
    res = public_register(offering["id"])
    assert res.status_code == 201, res.data
    assert res.data["portalUrl"].startswith("https://academy.")

    member = Member.objects.get(tenant_id="academy", email="sam@example.com")
    assert member.role == Role.LEARNER
    assert Enrollment.objects.filter(member=member, course=course).exists()
    classroom = Classroom.objects.get(offering__pk=offering["id"])
    assert CrewMembership.objects.filter(member=member, cohort_id=classroom.cohort_id).exists()

    portal = academy_client("sam@example.com")
    mine = portal.get("/api/programs/mine")
    assert mine.status_code == 200
    (cls,) = mine.data["classes"]
    assert cls["program"]["slug"] == "osha-10-test"
    assert cls["modules"][0]["title"] == "Focus Four"
    assert cls["liveClasses"][0]["durationMinutes"] == 240
    # The cohort's classroom lets them in.
    join = portal.post(f"/api/engage/classrooms/{cls['classroomId']}/join")
    assert join.status_code != 403


def test_existing_email_is_sent_to_sign_in(offering):
    assert public_register(offering["id"]).status_code == 201
    again = public_register(offering["id"])
    assert again.status_code == 400 and "email" in again.data


def test_weak_password_is_refused(offering):
    res = public_register(offering["id"], password="123")
    assert res.status_code == 400 and "password" in res.data


def test_company_books_seats_and_seats_field_employees_with_pins(offering, course):
    res = public_register(
        offering["id"],
        kind="company",
        displayName="Dana Coordinator",
        email="dana@builders.example",
        companyName="Builders Inc",
        seats=3,
        attending=False,
    )
    assert res.status_code == 201, res.data
    dana = Member.objects.get(email="dana@builders.example")
    assert dana.role == Role.B2C_CUSTOMER
    assert not Seat.objects.filter(member=dana).exists()

    portal = academy_client("dana@builders.example")
    (reg,) = portal.get("/api/programs/mine").data["coordinating"]
    assert reg["companyName"] == "Builders Inc" and reg["attendees"] == []

    field = portal.post(
        f"/api/programs/registrations/{reg['id']}/attendees",
        {"displayName": "Luis Ortega"},
        format="json",
    )
    assert field.status_code == 201, field.data
    username, pin = field.data["member"]["username"], field.data["pin"]
    luis = Member.objects.get(pk=field.data["member"]["id"])
    assert luis.email == "" and Enrollment.objects.filter(member=luis, course=course).exists()

    signed_in = APIClient().post(
        "/api/auth/pin", {"username": username, "pin": pin, "tenant": "academy"}, format="json"
    )
    assert signed_in.status_code == 200

    emailed = portal.post(
        f"/api/programs/registrations/{reg['id']}/attendees",
        {"displayName": "Kim Park", "email": "kim@builders.example"},
        format="json",
    )
    assert emailed.status_code == 201 and emailed.data["invited"] is True
    # The invite link is emailed to Kim only, never shown to the coordinator.
    assert "inviteLink" not in emailed.data
    assert "accept-invite" not in str(emailed.data)

    # Company employees share their own crew, apart from individual sign-ups.
    crews = set(
        CrewMembership.objects.filter(member__in=[luis, emailed.data["member"]["id"]]).values_list(
            "crew__name", flat=True
        )
    )
    assert crews == {"Builders Inc"}

    portal.post(
        f"/api/programs/registrations/{reg['id']}/attendees",
        {"displayName": "Third"},
        format="json",
    )
    full = portal.post(
        f"/api/programs/registrations/{reg['id']}/attendees",
        {"displayName": "Fourth"},
        format="json",
    )
    assert full.status_code == 400

    reset = portal.post(f"/api/programs/registrations/{reg['id']}/attendees/{luis.pk}/pin")
    assert reset.status_code == 200 and reset.data["pin"] != pin


def test_coordinators_only_manage_their_own_registration(offering):
    public_register(offering["id"], kind="company", email="a@a.example", companyName="A", seats=2)
    public_register(offering["id"], email="b@b.example")
    reg = Registration.objects.get(company_name="A")
    other = academy_client("b@b.example")
    res = other.post(
        f"/api/programs/registrations/{reg.pk}/attendees", {"displayName": "X"}, format="json"
    )
    assert res.status_code == 404


def test_capacity_is_enforced(offering):
    res = public_register(
        offering["id"], kind="company", email="big@co.example", companyName="Big", seats=5
    )
    assert res.status_code == 201
    full = public_register(offering["id"], email="late@example.com")
    assert full.status_code == 400 and "seats" in full.data


def test_closed_offerings_take_no_sign_ups(root, offering):
    root.patch(
        f"/api/programs/admin/offerings/{offering['id']}", {"status": "closed"}, format="json"
    )
    assert public_register(offering["id"]).status_code == 400


def test_signed_in_member_registers_for_another_offering(root, program, offering):
    public_register(offering["id"])
    second = root.post(
        f"/api/programs/admin/programs/{program['id']}/offerings",
        {"name": "April cohort", "startsOn": str(date.today() + timedelta(days=40))},
        format="json",
    )
    portal = academy_client("sam@example.com")
    res = portal.post(
        f"/api/programs/offerings/{second.data['id']}/register", {"kind": "individual"}
    )
    assert res.status_code == 201
    assert len(portal.get("/api/programs/mine").data["classes"]) == 2


def test_adding_a_course_later_enrolls_existing_seats(root, program, offering):
    public_register(offering["id"])
    extra = Course.objects.create(tenant_id="academy", title="Fall Protection", status="published")
    res = root.patch(
        f"/api/programs/admin/programs/{program['id']}",
        {"courseIds": [program["modules"][0]["id"], str(extra.pk)]},
        format="json",
    )
    assert res.status_code == 200
    assert Enrollment.objects.filter(member__email="sam@example.com", course=extra).exists()


def test_admin_sees_registrations(root, offering):
    public_register(offering["id"])
    res = root.get(f"/api/programs/admin/offerings/{offering['id']}/registrations")
    assert res.status_code == 200
    assert res.data[0]["seatsUsed"] == 1 and res.data[0]["contact"]["email"] == "sam@example.com"


def test_programs_admin_is_superadmin_only(acme, offering):
    make_member(acme, "boss", Role.TENANT_ADMIN)
    res = client_for(sign_in("boss"), tenant="acme").get("/api/programs/admin/programs")
    assert res.status_code == 403


def test_customer_tenant_members_can_not_use_academy_endpoints(acme):
    make_member(acme, "ada")
    res = client_for(sign_in("ada"), tenant="acme").get("/api/programs/mine")
    assert res.status_code == 403


def test_program_rows_are_tenant_isolated(offering, acme):
    rls.set_bypass(False)
    rls.set_tenant("acme")
    assert not Program.objects.exists()
    rls.set_tenant("academy")
    assert Program.objects.exists()


def test_public_sign_up_is_rate_limited_per_client_address(offering, monkeypatch):
    from apps.accounts.throttles import PublicSignUpThrottle

    monkeypatch.setattr(PublicSignUpThrottle, "THROTTLE_RATES", {"public_sign_up": "2/hour"})
    codes = [
        public_register(offering["id"], email=f"bulk{n}@example.com").status_code for n in range(3)
    ]
    assert codes == [201, 201, 429]


def test_export_includes_program_sign_ups_and_erasure_clears_their_phone(root, offering):
    res = public_register(
        offering["id"],
        kind="company",
        email="coord@builders.example",
        companyName="Builders Inc",
        phone="555-0100",
        seats=2,
    )
    assert res.status_code == 201, res.data
    contact = Member.objects.get(email="coord@builders.example")

    export = root.get(f"/api/members/{contact.pk}/export").json()
    [signup] = export["programRegistrations"]
    assert signup["phone"] == "555-0100" and signup["company_name"] == "Builders Inc"
    assert [s["offering__name"] for s in export["programSeats"]] == ["March cohort"]

    erased = root.post(f"/api/members/{contact.pk}/erase", {"confirm": True}, format="json")
    assert erased.status_code == 204
    registration = Registration.objects.get(contact=contact)
    assert registration.phone == "" and registration.company_name == "Builders Inc"
