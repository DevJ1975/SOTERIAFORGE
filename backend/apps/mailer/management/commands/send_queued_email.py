from django.core.management.base import BaseCommand

from apps.mailer import outbox


class Command(BaseCommand):
    help = "Deliver queued and retrying emails within the sending limits (cron, every minute)."

    def add_arguments(self, parser):
        parser.add_argument("--batch", type=int, default=100)

    def handle(self, *args, batch: int, **options):
        sent, waiting = outbox.deliver_due(batch)
        self.stdout.write(f"Email pass complete: {sent} sent, {waiting} still waiting.")
