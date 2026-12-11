from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.mailer import content, outbox
from apps.mailer.models import OutboundEmail
from apps.tenants import rls
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Send one test email now, to check the mail host settings and DNS."

    def add_arguments(self, parser):
        parser.add_argument("to", help="Where to send it (your own inbox).")
        parser.add_argument("--tenant", help="Tenant id, to see that tenant's branding.")

    def handle(self, *args, to: str, tenant: str | None, **options):
        org = None
        if tenant:
            with rls.bypass():
                org = Tenant.objects.filter(pk=tenant).first()
            if org is None:
                raise CommandError(f"No tenant {tenant!r}.")
        if settings.EMAIL_TRANSPORT == "ghl":
            self.stdout.write(f"Mail host: GoHighLevel (location {settings.GHL_LOCATION_ID})")
            self.stdout.write(f"From: {settings.GHL_EMAIL_FROM or settings.DEFAULT_FROM_EMAIL}")
        else:
            host = settings.MAIL_HOST_LABEL or "(none: console backend)"
            self.stdout.write(f"Mail host: {host}")
            self.stdout.write(f"From: {settings.DEFAULT_FROM_EMAIL}")
        email = outbox.send(
            "test", to, content.test_message(org.name if org else ""), tenant=org, urgent=True
        )
        if email.status == OutboundEmail.Status.SENT:
            self.stdout.write(self.style.SUCCESS(f"Sent. Message-ID {email.message_id}"))
            return
        raise CommandError(f"Not sent ({email.status}): {email.last_error}")
