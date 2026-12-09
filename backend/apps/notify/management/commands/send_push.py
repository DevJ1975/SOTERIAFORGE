from django.core.management.base import BaseCommand

from apps.notify import push


class Command(BaseCommand):
    help = "Send due push notifications to Apple (run from a cron every few minutes)."

    def handle(self, *args, **options):
        counts = push.send_due()
        self.stdout.write(
            f"push: {counts['sent']} sent, {counts['failed']} to retry, {counts['skipped']} skipped"
        )
