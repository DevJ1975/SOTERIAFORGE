"""GoHighLevel payments unlock Forge: a paid order seats or enrolls the buyer, a refund
or cancellation takes that access away again.

GHL calls `POST /api/integrations/ghl/payment` from a workflow (Payment Received or
Order Submitted, then a refund workflow). Everything here runs in the academy tenant,
inside the view's transaction, with RLS scoped to it.
"""

import logging
from dataclasses import dataclass

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import ProtectedError
from rest_framework.exceptions import ValidationError

from apps.accounts import services as member_services
from apps.accounts.emails import _base_url
from apps.accounts.models import Member, Role
from apps.audit.models import record
from apps.gamification.models import CrewMembership
from apps.learning.models import Enrollment
from apps.programs import services as programs
from apps.programs.models import Registration, Seat
from apps.tenants.library import PUBLIC_TENANT_ID

from .models import GhlPayment, GhlProduct

log = logging.getLogger(__name__)


@dataclass
class Order:
    order_id: str
    price_id: str = ""
    email: str = ""
    name: str = ""
    company: str = ""
    phone: str = ""
    quantity: int = 1
    amount_cents: int = 0


def paid(order: Order) -> GhlPayment:
    """Grant what `order` bought. Safe to call again for the same order."""
    payment, _ = GhlPayment.objects.select_for_update().get_or_create(
        tenant_id=PUBLIC_TENANT_ID,
        order_id=order.order_id,
        defaults={"status": GhlPayment.Status.UNMATCHED},
    )
    if payment.status in (GhlPayment.Status.APPLIED, GhlPayment.Status.REVOKED):
        return payment  # a retried webhook, or a late "paid" after a refund
    payment.ghl_price_id = order.price_id
    payment.quantity = max(order.quantity, 1)
    payment.amount_cents = order.amount_cents
    product = GhlProduct.objects.filter(
        tenant_id=PUBLIC_TENANT_ID, ghl_price_id=order.price_id, active=True
    ).first()
    payment.product = product
    if product is None:
        return _finish(
            payment, GhlPayment.Status.UNMATCHED, f"No Forge product for price {order.price_id!r}."
        )
    if not order.email:
        return _finish(payment, GhlPayment.Status.FAILED, "The order has no email address.")
    try:
        with transaction.atomic():
            member, is_new = _buyer(order, product, payment.quantity)
            payment.member = member
            payment.registration, payment.seats_granted = _grant(
                product, member, order, payment.quantity, payment
            )
    except ValidationError as exc:
        payment.member = payment.registration = None
        payment.seats_granted = 0
        return _finish(payment, GhlPayment.Status.FAILED, _text(exc))
    if not is_new:
        transaction.on_commit(lambda: _send_ready_email(member, product))
    return _finish(payment, GhlPayment.Status.APPLIED, "")


def revoked(order_id: str, reason: str = "refund") -> GhlPayment | None:
    """Take away what an order granted (refund, chargeback, cancelled subscription).

    Seats and untouched enrollments go; progress already made and certificates earned
    stay on record.
    """
    payment = (
        GhlPayment.objects.select_for_update(of=("self",))
        .select_related("product", "registration")
        .filter(tenant_id=PUBLIC_TENANT_ID, order_id=order_id)
        .first()
    )
    if payment is None:
        return None
    if payment.status != GhlPayment.Status.APPLIED:
        if payment.status in (GhlPayment.Status.UNMATCHED, GhlPayment.Status.FAILED):
            _finish(payment, GhlPayment.Status.REVOKED, f"{reason} before access was granted")
        return payment
    product = payment.product
    others = GhlPayment.objects.filter(
        tenant_id=PUBLIC_TENANT_ID, status=GhlPayment.Status.APPLIED
    ).exclude(pk=payment.pk)
    if payment.registration is not None:
        if others.filter(registration=payment.registration).exists():
            # Another paid order still holds this registration: take back only this
            # order's places.
            in_use = programs.remove_seats(payment.registration, _seats_granted(payment))
            if in_use:
                reason = f"{reason}; {in_use} refunded place(s) still filled, remove by hand"
        else:
            _cancel_registration(payment.registration)
    elif product is not None and product.course_id and payment.member_id:
        still_paid = others.filter(
            member_id=payment.member_id, product__course_id=product.course_id
        ).exists()
        if not still_paid:
            _drop_untouched(
                Enrollment.objects.filter(course_id=product.course_id, member_id=payment.member_id)
            )
    return _finish(payment, GhlPayment.Status.REVOKED, reason)


# --- helpers -------------------------------------------------------------------
def _finish(payment: GhlPayment, status: str, detail: str) -> GhlPayment:
    payment.status, payment.detail = status, detail[:300]
    payment.save()
    record(
        action=f"crm.payment.{status}",
        tenant=payment.tenant,
        target=payment,
        order=payment.order_id,
        price=payment.ghl_price_id,
    )
    if status in (GhlPayment.Status.UNMATCHED, GhlPayment.Status.FAILED):
        log.warning("GHL payment %s needs attention: %s", payment.order_id, detail)
    return payment


def _text(exc: ValidationError) -> str:
    detail = exc.detail
    if isinstance(detail, dict):
        detail = [
            str(m) for msgs in detail.values() for m in (msgs if isinstance(msgs, list) else [msgs])
        ]
    if isinstance(detail, list):
        return " ".join(str(m) for m in detail)
    return str(detail)


def _buyer(order: Order, product: GhlProduct, quantity: int) -> tuple[Member, bool]:
    """The academy account for the order's email, invited if it doesn't exist yet."""
    tenant = programs.public_tenant()
    member = Member.objects.filter(tenant=tenant, email__iexact=order.email).first()
    if member is not None:
        if member.status == Member.Status.DEACTIVATED:
            raise ValidationError("The buyer's academy account is suspended.")
        return member, False
    company = product.offering_id and product.seats * quantity > 1
    member, raw = member_services.invite(
        None,
        tenant,
        email=order.email,
        role=Role.B2C_CUSTOMER if company else Role.LEARNER,
        display_name=order.name[:150],
    )
    transaction.on_commit(lambda: member_services.send_invite(member, raw))
    return member, True


def _grant(
    product: GhlProduct, member: Member, order: Order, quantity: int, payment: GhlPayment
) -> tuple[Registration | None, int]:
    """Give `member` what the order bought. Returns the registration it went to and the
    places this order added there.

    A repeat purchase (same buyer, same class) doesn't fail on "already registered":
    it tops up the buyer's registration (or reopens it after an earlier refund), so a
    second seat, a bigger team or a re-purchase after a refund all just work.
    """
    if product.course_id:
        Enrollment.objects.get_or_create(
            tenant_id=PUBLIC_TENANT_ID, course_id=product.course_id, member=member
        )
        return None, 0
    seats = product.seats * quantity
    existing = (
        Registration.objects.select_for_update()
        .filter(offering=product.offering, contact=member)
        .first()
    )
    if existing is not None:
        return existing, _repeat(existing, seats, order, payment)
    if seats == 1:
        registration = programs.register(
            product.offering, member, kind=Registration.Kind.INDIVIDUAL, phone=order.phone
        )
        return registration, 1
    # A team purchase: the buyer fills the seats from the portal, as for any company.
    registration = programs.register(
        product.offering,
        member,
        kind=Registration.Kind.COMPANY,
        company_name=order.company or f"{member.label}'s team",
        phone=order.phone,
        seats=seats,
        attending=False,
    )
    return registration, seats


def _repeat(registration: Registration, seats: int, order: Order, payment: GhlPayment) -> int:
    """The buyer already has a registration for this class. Returns places added."""
    paid_for = (
        GhlPayment.objects.filter(registration=registration, status=GhlPayment.Status.APPLIED)
        .exclude(pk=payment.pk)
        .exists()
    )
    if registration.status == Registration.Status.CONFIRMED and not paid_for:
        # Registered without paying (e.g. signed up in the portal first): this order pays
        # for it, growing it only if the order bought more places than it holds.
        extra = max(seats - registration.seats, 0)
        if extra:
            programs.add_seats(registration, extra, company_name=order.company, phone=order.phone)
        return extra
    # Another paid order already covers it (top-up), or it was refunded (reopen).
    return programs.add_seats(registration, seats, company_name=order.company, phone=order.phone)


def _seats_granted(payment: GhlPayment) -> int:
    if payment.seats_granted:
        return payment.seats_granted
    product = payment.product
    return (product.seats if product else 1) * max(payment.quantity, 1)


def _cancel_registration(registration: Registration) -> None:
    registration = Registration.objects.select_for_update().get(pk=registration.pk)
    registration.status = Registration.Status.CANCELLED
    registration.save(update_fields=["status"])
    seats = list(Seat.objects.filter(registration=registration).select_related("offering"))
    members = [s.member_id for s in seats]
    offering = registration.offering
    CrewMembership.objects.filter(cohort=offering.cohort, member_id__in=members).delete()
    Seat.objects.filter(registration=registration).delete()
    registration.seat_invites.filter(status="pending").delete()
    # Learners still seated through another registration keep their enrollments.
    still_seated = set(
        Seat.objects.filter(offering__program=offering.program, member_id__in=members).values_list(
            "member_id", flat=True
        )
    )
    course_ids = offering.program.program_courses.values_list("course_id", flat=True)
    _drop_untouched(
        Enrollment.objects.filter(
            course_id__in=list(course_ids),
            member_id__in=[m for m in members if m not in still_seated],
        )
    )


def _drop_untouched(enrollments) -> None:
    """Remove enrollments nobody has started; keep any with progress as the record."""
    untouched = enrollments.filter(
        progress_pct=0, completed_at__isnull=True, last_activity_at__isnull=True
    )
    for enrollment in untouched:
        try:
            with transaction.atomic():
                enrollment.delete()
        except ProtectedError:  # something already hangs off it: keep it as the record
            pass


def _send_ready_email(member: Member, product: GhlProduct) -> None:
    if not member.email:
        return
    try:
        send_mail(
            f"You're in: {product.label}",
            (
                f"Hi {member.label},\n\nThanks for your purchase. {product.label} is ready in "
                f"Soteria Forge.\n\nSign in here: {_base_url(member)}\n"
            ),
            settings.DEFAULT_FROM_EMAIL,
            [member.email],
            fail_silently=False,
        )
    except Exception:
        log.exception("Could not send purchase email")
