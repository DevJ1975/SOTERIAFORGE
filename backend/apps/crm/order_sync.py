"""Pull paid and refunded orders and invoices from GoHighLevel and apply them, so
payments unlock Forge without a GHL workflow or webhook secret.

Runs from the crm-worker cron with the same Private Integration Token as the contact
sync (scopes `payments/orders.readonly` and `invoices.readonly`). `payments.paid` and
`payments.revoked` are idempotent, so overlapping runs and the optional webhook can't
double-apply an order.
"""

import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.tenants import rls
from apps.tenants.library import PUBLIC_TENANT_ID

from . import payments
from .ghl import Client
from .models import GhlPayment, GhlProduct

log = logging.getLogger(__name__)

LOOKBACK_DAYS = 30
PAGE = 100
MAX_PAGES = 20
INVOICE_PREFIX = "invoice:"


def _orders(client: Client, payment_status: str, start: str):
    for page in range(MAX_PAGES):
        rows, total = client.list_orders(
            payment_status=payment_status, start=start, offset=page * PAGE, limit=PAGE
        )
        yield from rows
        if not rows or (page + 1) * PAGE >= total:
            return


def _id(value) -> str:
    if isinstance(value, dict):
        return str(value.get("_id") or value.get("id") or "")
    return str(value or "")


def _cents(value) -> int:
    try:
        return max(round(float(str(value).replace(",", "").replace("$", "")) * 100), 0)
    except (TypeError, ValueError):
        return 0


def to_order(detail: dict, mapped: set[str]) -> payments.Order:
    """Turn a GHL order into what `payments.paid` needs. Prefers a mapped price."""
    items = detail.get("items") or []
    chosen = next((i for i in items if _id(i.get("price")) in mapped), items[0] if items else {})
    contact = detail.get("contactSnapshot") or {}
    name = contact.get("name") or " ".join(
        p for p in (contact.get("firstName", ""), contact.get("lastName", "")) if p
    )
    try:
        quantity = max(int(chosen.get("qty") or 1), 1)
    except (TypeError, ValueError):
        quantity = 1
    return payments.Order(
        order_id=str(detail.get("_id") or ""),
        price_id=_id(chosen.get("price")),
        email=(contact.get("email") or "").strip(),
        name=name.strip(),
        company=(contact.get("companyName") or "").strip(),
        phone=(contact.get("phone") or "").strip(),
        quantity=quantity,
        amount_cents=_cents(detail.get("amount")),
    )


def invoice_to_order(invoice: dict, mapped: set[str]) -> payments.Order:
    """Turn a paid GHL invoice into an order. Its id is prefixed so it never meets an
    order id."""
    items = invoice.get("invoiceItems") or []
    chosen = next(
        (i for i in items if str(i.get("priceId") or "") in mapped), items[0] if items else {}
    )
    contact = invoice.get("contactDetails") or {}
    try:
        quantity = max(int(chosen.get("qty") or 1), 1)
    except (TypeError, ValueError):
        quantity = 1
    return payments.Order(
        order_id=f"{INVOICE_PREFIX}{invoice.get('_id') or ''}",
        price_id=str(chosen.get("priceId") or ""),
        email=(contact.get("email") or "").strip(),
        name=(contact.get("name") or "").strip(),
        company=(contact.get("companyName") or "").strip(),
        phone=(contact.get("phoneNo") or "").strip(),
        quantity=quantity,
        amount_cents=_cents(invoice.get("amountPaid") or invoice.get("total")),
    )


def _invoices(client: Client, status: str, start: str):
    for page in range(MAX_PAGES):
        rows, total = client.list_invoices(status=status, start=start, offset=page * PAGE)
        yield from rows
        if not rows or (page + 1) * PAGE >= total:
            return


def _from_invoice(row: dict) -> bool:
    """An order GHL made for a paid invoice: the invoice pull applies it instead."""
    source = " ".join(str(row.get(k) or "") for k in ("sourceType", "sourceSubType")).lower()
    return "invoice" in source


def sync(client: Client) -> dict:
    """Apply new paid orders and invoices, and new refunds, from the last 30 days."""
    start = (timezone.now() - timedelta(days=LOOKBACK_DAYS)).date().isoformat()
    counts = {"applied": 0, "unmatched": 0, "failed": 0, "revoked": 0}
    with rls.bypass():
        known = dict(
            GhlPayment.objects.filter(tenant_id=PUBLIC_TENANT_ID).values_list("order_id", "status")
        )
        mapped = set(
            GhlProduct.objects.filter(tenant_id=PUBLIC_TENANT_ID, active=True).values_list(
                "ghl_price_id", flat=True
            )
        )
    done = (GhlPayment.Status.APPLIED, GhlPayment.Status.REVOKED)

    def grant(order: payments.Order) -> None:
        rls.set_tenant(PUBLIC_TENANT_ID)
        try:
            with transaction.atomic():
                payment = payments.paid(order)
        finally:
            rls.set_tenant(None)
        counts[payment.status] = counts.get(payment.status, 0) + 1
        known[order.order_id] = payment.status

    def take_back(order_id: str) -> None:
        if known.get(order_id) in (None, GhlPayment.Status.REVOKED):
            return  # never granted here, or already taken back
        rls.set_tenant(PUBLIC_TENANT_ID)
        try:
            with transaction.atomic():
                payment = payments.revoked(order_id, "refunded in GoHighLevel")
        finally:
            rls.set_tenant(None)
        if payment is not None and payment.status == GhlPayment.Status.REVOKED:
            counts["revoked"] += 1
            known[order_id] = payment.status

    for row in _orders(client, "paid", start):
        order_id = _id(row)
        if not order_id or known.get(order_id) in done or _from_invoice(row):
            continue
        order = to_order(client.get_order(order_id), mapped)
        if order.order_id:
            grant(order)
    for row in _orders(client, "refunded", start):
        take_back(_id(row))

    # Invoices (companies paying by invoice rather than at checkout).
    for invoice in _invoices(client, "paid", start):
        if not invoice.get("_id") or known.get(INVOICE_PREFIX + str(invoice["_id"])) in done:
            continue
        grant(invoice_to_order(invoice, mapped))
    for status in ("refunded", "void"):
        for invoice in _invoices(client, status, start):
            if invoice.get("_id"):
                take_back(INVOICE_PREFIX + str(invoice["_id"]))
    return counts
