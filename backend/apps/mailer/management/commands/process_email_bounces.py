from django.conf import settings
from django.core.management.base import BaseCommand

from apps.mailer import bounces


class Command(BaseCommand):
    help = "Read bounce notices from the sending mailbox over IMAP (cron, every 15 minutes)."

    def handle(self, *args, **options):
        if not settings.EMAIL_BOUNCE_IMAP_HOST:
            self.stdout.write("Bounce processing is off (EMAIL_BOUNCE_IMAP_HOST is not set).")
            return
        read, suppressed = bounces.poll_mailbox()
        self.stdout.write(f"Read {read} new message(s); stopped emailing {suppressed} address(es).")
