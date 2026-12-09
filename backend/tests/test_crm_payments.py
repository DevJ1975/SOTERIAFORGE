# ruff: noqa: F811  (fixtures shared from test_programs are imported, then requested)
"""GoHighLevel payments unlock Forge: a paid order seats or enrolls the buyer, retries
don't double up, unknown prices wait for a person, and a refund takes access away."""

import pytest
from django.core import mail
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.accounts.models import Member
from apps.audit.models import AuditEntry
from apps.crm.models import GhlPayment, GhlProduct
from apps.learning.models import Course, Enrollment
from apps.programs.models import Registration, Seat
from tests.test_programs import course, offering, program, root  # noqa: F401

pytestmark = pytest.mark.django_db

SECRET = "whsec-test"


@pytest.fixture(autouse=True)
def secret(settings):
    settings.GHL_WEBHOOK_SECRET = SECRET


def hook(secret=SECRET, **body):
    data = {
        "event": "paid",
        "orderId": "ord-1",
        "priceId": "price-seat",
        "email": "pat@example.com",
        "firstName": "Pat",
        "lastName": "Lee",
        "amount": "497.00",
        **body,
    }
    client = APIClient()
    headers = {"HTTP_X_FORGE_WEBHOOK_SECRET": secret} if secret is not None else {}
    return client.post("/api/integrations/ghl/payment", data, format="json", **headers)


@pytest.fixture
def seat_price(offering):
    call_command(
        "ghl_products", "set", "price-seat", "--label", "Cohort seat", "--offering", offering["id"]
    )
    return GhlProduct.objects.get(ghl_price_id="price-seat")


@pytest.fixture
def team_price(offering):
    call_command(
        "ghl_products",
        "set",
        "price-team",
        "--label",
        "Team of 3",
        "--offering",
        offering["id"],
        "--seats",
        "3",
    )
    return GhlProduct.objects.get(ghl_price_id="price-team")


def test_without_a_secret_configured_nothing_is_granted(settings, seat_price):
    settings.GHL_WEBHOOK_SECRET = ""
    assert hook().status_code == 503
    assert not GhlPayment.objects.exists()


@pytest.mark.parametrize("given", [None, "", "wrong"])
def test_a_wrong_secret_is_refused(seat_price, given):
    assert hook(secret=given).status_code == 403
    assert not GhlPayment.objects.exists()


def test_a_paid_seat_invites_a_new_buyer_and_seats_them(
    seat_price, offering, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        res = hook()
    assert res.status_code == 200, res.data
    assert res.data == {"status": "applied"}
    member = Member.objects.get(tenant_id="academy", email="pat@example.com")
    assert member.status == Member.Status.INVITED
    assert member.display_name == "Pat Lee"
    registration = Registration.objects.get(contact=member)
    assert registration.kind == "individual"
    assert Seat.objects.filter(registration=registration, member=member).exists()
    assert Enrollment.objects.filter(member=member).count() == 1
    payment = GhlPayment.objects.get(order_id="ord-1")
    assert (payment.amount_cents, payment.registration) == (49700, registration)
    assert len(mail.outbox) == 1  # the set-your-password invite
    assert AuditEntry.objects.filter(action="crm.payment.applied").exists()


def test_a_retried_webhook_grants_once(seat_price):
    assert hook().data == {"status": "applied"}
    assert hook().data == {"status": "applied"}
    assert Registration.objects.count() == 1
    assert GhlPayment.objects.count() == 1


def test_an_existing_learner_is_seated_and_told_it_is_ready(
    seat_price, django_capture_on_commit_callbacks
):
    Member.objects.create(
        tenant_id="academy", email="pat@example.com", role="learner", status="active"
    )
    with django_capture_on_commit_callbacks(execute=True):
        assert hook(email="PAT@example.com").data == {"status": "applied"}
    assert Member.objects.filter(email__iexact="pat@example.com").count() == 1
    assert Seat.objects.count() == 1
    assert mail.outbox[0].subject == "You're in: Cohort seat"


def test_a_team_purchase_reserves_seats_for_the_buyer_to_fill(team_price):
    res = hook(orderId="ord-team", priceId="price-team", quantity="1", company="Builders Inc")
    assert res.data == {"status": "applied"}
    buyer = Member.objects.get(email="pat@example.com")
    assert buyer.role == "b2c_customer"
    registration = Registration.objects.get(contact=buyer)
    assert (registration.kind, registration.seats, registration.company_name) == (
        "company",
        3,
        "Builders Inc",
    )
    assert not Seat.objects.exists()  # the buyer adds their people from the portal


def test_an_unknown_price_waits_for_a_person_and_can_be_retried(offering):
    assert hook(priceId="price-new").data == {"status": "unmatched"}
    assert not Member.objects.filter(email="pat@example.com").exists()
    call_command(
        "ghl_products", "set", "price-new", "--label", "Seat", "--offering", offering["id"]
    )
    assert hook(priceId="price-new").data == {"status": "applied"}


def test_a_full_class_fails_without_leaving_an_account_behind(
    seat_price, offering, django_capture_on_commit_callbacks
):
    seat_price.offering.capacity = 0
    seat_price.offering.save()
    with django_capture_on_commit_callbacks(execute=True):
        assert hook().data == {"status": "failed"}
    payment = GhlPayment.objects.get()
    assert "left" in payment.detail or "seat" in payment.detail.lower()
    assert not Member.objects.filter(email="pat@example.com").exists()
    assert not mail.outbox


def test_a_refund_cancels_the_seat_and_untouched_enrollments(seat_price):
    hook()
    member = Member.objects.get(email="pat@example.com")
    res = hook(event="refunded")
    assert res.data == {"status": "revoked"}
    assert Registration.objects.get().status == "cancelled"
    assert not Seat.objects.exists()
    assert not Enrollment.objects.filter(member=member).exists()
    # A late "paid" for the same order doesn't bring access back.
    assert hook().data == {"status": "revoked"}
    assert not Seat.objects.exists()


def test_a_refund_keeps_enrollments_with_progress_as_the_record(seat_price):
    hook()
    enrollment = Enrollment.objects.get()
    enrollment.progress_pct = 40
    enrollment.save()
    hook(event="refunded")
    assert Enrollment.objects.filter(pk=enrollment.pk).exists()
    assert not Seat.objects.exists()


def test_a_refund_for_an_unknown_order_is_a_no_op(seat_price):
    assert hook(event="refunded", orderId="nope").data == {"status": "unknown order"}


def test_a_course_price_enrolls_and_a_cancellation_unenrolls(db):
    course = Course.objects.create(tenant_id="academy", title="Forklift", status="published")
    call_command(
        "ghl_products", "set", "price-sim", "--label", "ForkliftSim", "--course", str(course.pk)
    )
    assert hook(priceId="price-sim", orderId="sub-1").data == {"status": "applied"}
    assert Enrollment.objects.filter(course=course).count() == 1
    assert hook(event="cancelled", orderId="sub-1").data == {"status": "revoked"}
    assert not Enrollment.objects.filter(course=course).exists()


def test_snake_case_fields_and_a_name_field_work_too(seat_price):
    res = APIClient().post(
        "/api/integrations/ghl/payment",
        {"order_id": "ord-9", "price_id": "price-seat", "email": "kim@example.com", "name": "Kim"},
        format="json",
        HTTP_X_FORGE_WEBHOOK_SECRET=SECRET,
    )
    assert res.data == {"status": "applied"}, res.data
    assert Member.objects.get(email="kim@example.com").display_name == "Kim"


# --- pulling orders from GHL (no workflow or webhook secret needed) --------------------
class FakeGhl:
    """Stands in for the GHL client: orders by payment status, and their details."""

    def __init__(self):
        self.paid, self.refunded, self.details = [], [], {}
        self.invoices = {"paid": [], "refunded": [], "void": []}

    def add_invoice(self, invoice_id, price_id="price-seat", qty=1, status="paid"):
        self.invoices[status].append(
            {
                "_id": invoice_id,
                "amountPaid": 497 * qty,
                "contactDetails": {
                    "email": "ops@acme.example",
                    "name": "Avery Ops",
                    "companyName": "Acme",
                },
                "invoiceItems": [{"priceId": price_id, "qty": qty, "name": "Seat"}],
            }
        )

    def list_invoices(self, *, status, start, offset=0, limit=100):
        rows = self.invoices.get(status, [])
        return rows[offset : offset + limit], len(rows)

    def add(self, order_id, price_id="price-seat", email="sam@example.com", qty=1):
        self.paid.append({"_id": order_id})
        self.details[order_id] = {
            "_id": order_id,
            "amount": 497,
            "contactSnapshot": {"email": email, "firstName": "Sam", "lastName": "Ruiz"},
            "items": [
                {"qty": 1, "price": {"_id": "upsell"}},
                {"qty": qty, "price": {"_id": price_id}},
            ],
        }

    def list_orders(self, *, payment_status, start, offset=0, limit=100):
        rows = self.paid if payment_status == "paid" else self.refunded
        return rows[offset : offset + limit], len(rows)

    def get_order(self, order_id):
        return self.details[order_id]


def test_order_sync_applies_paid_orders_once_and_revokes_refunds(seat_price):
    from apps.crm import order_sync

    ghl = FakeGhl()
    ghl.add("ord-a")
    counts = order_sync.sync(ghl)
    assert counts["applied"] == 1
    payment = GhlPayment.objects.get(order_id="ord-a")
    assert payment.status == "applied"
    assert payment.ghl_price_id == "price-seat"  # the mapped item, not the first
    assert payment.amount_cents == 49700
    assert Seat.objects.count() == 1
    assert Member.objects.filter(email="sam@example.com").exists()

    assert order_sync.sync(ghl)["applied"] == 0  # already applied, not fetched again

    ghl.refunded.append({"_id": "ord-a"})
    assert order_sync.sync(ghl)["revoked"] == 1
    assert GhlPayment.objects.get(order_id="ord-a").status == "revoked"
    assert not Seat.objects.exists()
    assert order_sync.sync(ghl)["revoked"] == 0


def test_order_sync_leaves_unmapped_orders_for_later(offering):
    from apps.crm import order_sync

    ghl = FakeGhl()
    ghl.add("ord-b", price_id="price-later")
    assert order_sync.sync(ghl)["unmatched"] == 1
    call_command(
        "ghl_products", "set", "price-later", "--label", "Seat", "--offering", offering["id"]
    )
    assert order_sync.sync(ghl)["applied"] == 1


def test_order_sync_ignores_refunds_it_never_granted(seat_price):
    from apps.crm import order_sync

    ghl = FakeGhl()
    ghl.refunded.append({"_id": "ord-elsewhere"})
    assert order_sync.sync(ghl)["revoked"] == 0
    assert not GhlPayment.objects.exists()


def test_a_paid_invoice_seats_the_company_and_a_refund_takes_it_back(team_price):
    from apps.crm import order_sync

    ghl = FakeGhl()
    ghl.add_invoice("inv-1", price_id="price-team")
    # GHL also records an order for the paid invoice; it must not count twice.
    ghl.paid.append({"_id": "ord-from-inv", "sourceType": "invoice"})
    assert order_sync.sync(ghl)["applied"] == 1
    payment = GhlPayment.objects.get()
    assert payment.order_id == "invoice:inv-1"
    assert payment.amount_cents == 49700
    registration = Registration.objects.get()
    assert registration.company_name == "Acme"
    assert registration.seats == 3
    assert order_sync.sync(ghl)["applied"] == 0

    ghl.invoices["refunded"].append({"_id": "inv-1"})
    assert order_sync.sync(ghl)["revoked"] == 1
    assert Registration.objects.get().status == "cancelled"


# --- repeat purchases: same buyer, same class -----------------------------------
def test_a_second_seat_for_the_same_class_tops_up_instead_of_failing(seat_price):
    assert hook(orderId="ord-1").data == {"status": "applied"}
    res = hook(orderId="ord-2", company="Pat's Crew")
    assert res.data == {"status": "applied"}, GhlPayment.objects.get(order_id="ord-2").detail
    registration = Registration.objects.get()
    # Two places now: Pat keeps theirs and can hand the second one out from the portal.
    assert (registration.kind, registration.seats, registration.company_name) == (
        "company",
        2,
        "Pat's Crew",
    )
    assert Seat.objects.filter(registration=registration).count() == 1
    assert GhlPayment.objects.get(order_id="ord-2").seats_granted == 1


def roomy(product):
    product.offering.capacity = 50
    product.offering.save()


def test_a_second_team_pack_adds_its_seats(team_price):
    roomy(team_price)
    hook(orderId="ord-a", priceId="price-team", company="Builders Inc")
    assert hook(orderId="ord-b", priceId="price-team", quantity="2").data == {"status": "applied"}
    registration = Registration.objects.get()
    assert (registration.kind, registration.seats, registration.company_name) == (
        "company",
        9,
        "Builders Inc",
    )


def test_refunding_a_top_up_takes_back_only_its_seats(team_price):
    roomy(team_price)
    hook(orderId="ord-a", priceId="price-team")
    hook(orderId="ord-b", priceId="price-team")
    assert Registration.objects.get().seats == 6
    assert hook(event="refunded", orderId="ord-b").data == {"status": "revoked"}
    registration = Registration.objects.get()
    assert (registration.status, registration.seats) == ("confirmed", 3)
    # Refunding the last paid order cancels the registration as before.
    hook(event="refunded", orderId="ord-a")
    assert Registration.objects.get().status == "cancelled"


def test_a_refunded_top_up_keeps_places_already_filled(seat_price):
    hook(orderId="ord-1")
    hook(orderId="ord-2")
    registration = Registration.objects.get()
    friend = Member.objects.create(
        tenant_id="academy", email="sam@example.com", role="learner", status="active"
    )
    Seat.objects.create(
        tenant_id="academy",
        offering=registration.offering,
        registration=registration,
        member=friend,
    )
    hook(event="refunded", orderId="ord-2")
    registration.refresh_from_db()
    assert registration.seats == 2  # both places are in use, so neither is taken away
    assert "remove by hand" in GhlPayment.objects.get(order_id="ord-2").detail


def test_buying_again_after_a_refund_reopens_the_registration(seat_price):
    hook(orderId="ord-1")
    hook(event="refunded", orderId="ord-1")
    member = Member.objects.get(email="pat@example.com")
    assert hook(orderId="ord-2").data == {"status": "applied"}
    registration = Registration.objects.get()
    assert (registration.status, registration.seats, registration.kind) == (
        "confirmed",
        1,
        "individual",
    )
    assert Seat.objects.filter(registration=registration, member=member).exists()
    assert Enrollment.objects.filter(member=member).exists()


def test_paying_for_a_class_already_signed_up_for_adopts_the_registration(seat_price):
    hook(orderId="ord-1")
    # As if Pat had registered in the portal without a paid order behind it.
    GhlPayment.objects.filter(order_id="ord-1").delete()
    assert hook(orderId="ord-2").data == {"status": "applied"}
    registration = Registration.objects.get()
    assert (registration.seats, registration.kind) == (1, "individual")
    assert GhlPayment.objects.get(order_id="ord-2").registration == registration


def test_a_renewed_course_survives_the_old_order_being_cancelled(db):
    course = Course.objects.create(tenant_id="academy", title="Forklift", status="published")
    call_command(
        "ghl_products", "set", "price-sim", "--label", "ForkliftSim", "--course", str(course.pk)
    )
    assert hook(priceId="price-sim", orderId="sub-1").data == {"status": "applied"}
    assert hook(priceId="price-sim", orderId="sub-2").data == {"status": "applied"}
    assert Enrollment.objects.filter(course=course).count() == 1
    hook(event="cancelled", orderId="sub-1")
    assert Enrollment.objects.filter(course=course).exists()  # sub-2 still pays for it
    hook(event="cancelled", orderId="sub-2")
    assert not Enrollment.objects.filter(course=course).exists()
