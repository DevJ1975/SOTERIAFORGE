"""Pull paid and refunded orders from GoHighLevel and apply them, so payments unlock
Forge without a GHL workflow or webhook secret.

Runs from the crm-worker cron with the same Private Integration Token as the contact
sync (scope `payments/orders.readonly`). `payments.paid` and `payments.revoked` are
idempotent, so overlapping runs and the optional webhook can't double-apply an order.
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


def sync(client: Client) -> dict:
    """Apply new paid orders and new refunds from the last 30 days."""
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
    for row in _orders(client, "paid", start):
        order_id = _id(row)
        if not order_id or known.get(order_id) in (
            GhlPayment.Status.APPLIED,
            GhlPayment.Status.REVOKED,
        ):
            continue
        order = to_order(client.get_order(order_id), mapped)
        if not order.order_id:
            continue
        rls.set_tenant(PUBLIC_TENANT_ID)
        try:
            with transaction.atomic():
                payment = payments.paid(order)
        finally:
            rls.set_tenant(None)
        counts[payment.status] = counts.get(payment.status, 0) + 1
    for row in _orders(client, "refunded", start):
        order_id = _id(row)
        if known.get(order_id) in (None, GhlPayment.Status.REVOKED):
            continue  # never granted here, or already taken back
        rls.set_tenant(PUBLIC_TENANT_ID)
        try:
            with transaction.atomic():
                payment = payments.revoked(order_id, "refunded in GoHighLevel")
        finally:
            rls.set_tenant(None)
        if payment is not None and payment.status == GhlPayment.Status.REVOKED:
            counts["revoked"] += 1
            known[order_id] = payment.status
    return counts
