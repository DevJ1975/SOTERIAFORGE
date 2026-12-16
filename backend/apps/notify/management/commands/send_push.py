from django.core.management.base import BaseCommand

from apps.notify import push


class Command(BaseCommand):
    help = "Send due push notifications to Apple (run from a cron every few minutes)."

    def handle(self, *args, **options):
        counts = push.send_due()
        # The VPS jobs loop runs this every minute: say nothing when there was nothing.
        if not any(counts.values()):
            return
        self.stdout.write(
            f"push: {counts['sent']} sent, {counts['failed']} to retry, {counts['skipped']} skipped"
        )
