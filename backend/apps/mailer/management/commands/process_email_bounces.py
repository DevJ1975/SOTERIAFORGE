from django.conf import settings
from django.core.management.base import BaseCommand

from apps.mailer import bounces, ghl_transport


class Command(BaseCommand):
    help = (
        "Find bounced emails (cron, every 15 minutes): over IMAP for SMTP sending, and by "
        "asking GoHighLevel about each recent email when FORGE_EMAIL_TRANSPORT=ghl."
    )

    def handle(self, *args, **options):
        if settings.EMAIL_TRANSPORT == "ghl":
            checked, suppressed = ghl_transport.delivery_check()
            self.stdout.write(
                f"Checked {checked} email(s) with GoHighLevel; "
                f"stopped emailing {suppressed} address(es)."
            )
        if not settings.EMAIL_BOUNCE_IMAP_HOST:
            self.stdout.write("IMAP bounce reading is off (EMAIL_BOUNCE_IMAP_HOST is not set).")
            return
        read, suppressed = bounces.poll_mailbox()
        self.stdout.write(f"Read {read} new message(s); stopped emailing {suppressed} address(es).")
