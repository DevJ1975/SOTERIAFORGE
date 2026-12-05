"""Map GoHighLevel prices to what they buy in Forge.

manage.py ghl_products list
manage.py ghl_products set <price id> --label "Cohort seat" --offering <id> [--seats 10]
manage.py ghl_products set <price id> --label "Forklift basics" --course <id>
manage.py ghl_products off <price id>
manage.py ghl_products payments            # recent orders, newest first
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.crm.models import GhlPayment, GhlProduct
from apps.learning.models import Course
from apps.programs.models import Offering
from apps.tenants import rls
from apps.tenants.library import PUBLIC_TENANT_ID


class Command(BaseCommand):
    help = "List or change which Forge offering or course each GoHighLevel price unlocks."

    def add_arguments(self, parser):
        sub = parser.add_subparsers(dest="action", required=True)
        sub.add_parser("list")
        sub.add_parser("payments")
        s = sub.add_parser("set")
        s.add_argument("price_id")
        s.add_argument("--label", required=True)
        target = s.add_mutually_exclusive_group(required=True)
        target.add_argument("--offering")
        target.add_argument("--course")
        s.add_argument("--seats", type=int, default=1)
        off = sub.add_parser("off")
        off.add_argument("price_id")

    def handle(self, *args, action, **opts):
        with rls.bypass(), transaction.atomic():
            getattr(self, f"_{action}")(**opts)

    def _list(self, **_):
        for p in GhlProduct.objects.filter(tenant_id=PUBLIC_TENANT_ID):
            target = f"offering {p.offering_id}" if p.offering_id else f"course {p.course_id}"
            state = "" if p.active else "  (off)"
            self.stdout.write(f"{p.ghl_price_id}  {p.label}  -> {target} x{p.seats}{state}")

    def _payments(self, **_):
        for p in GhlPayment.objects.filter(tenant_id=PUBLIC_TENANT_ID)[:50]:
            self.stdout.write(
                f"{p.created_at:%Y-%m-%d %H:%M}  {p.order_id}  {p.status}  {p.detail}"
            )

    def _set(self, price_id, label, offering=None, course=None, seats=1, **_):
        if seats < 1:
            raise CommandError("--seats must be at least 1.")
        fields = {"label": label, "seats": seats, "active": True, "offering": None, "course": None}
        if offering:
            fields["offering"] = Offering.objects.filter(
                pk=offering, tenant_id=PUBLIC_TENANT_ID
            ).first() or self._missing("offering", offering)
        else:
            fields["course"] = Course.objects.filter(
                pk=course, tenant_id=PUBLIC_TENANT_ID
            ).first() or self._missing("course", course)
        product, created = GhlProduct.objects.update_or_create(
            tenant_id=PUBLIC_TENANT_ID, ghl_price_id=price_id, defaults=fields
        )
        self.stdout.write(f"{'Added' if created else 'Updated'} {product}")

    def _off(self, price_id, **_):
        if not GhlProduct.objects.filter(tenant_id=PUBLIC_TENANT_ID, ghl_price_id=price_id).update(
            active=False
        ):
            raise CommandError(f"No product for price {price_id}.")
        self.stdout.write(f"Turned off {price_id}")

    @staticmethod
    def _missing(kind, pk):
        raise CommandError(f"No academy {kind} {pk}.")
