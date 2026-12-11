"""Send course-completion webhooks to tenants' other systems (every 5 minutes)."""

from django.core.management.base import BaseCommand

from apps.learning import delivery


class Command(BaseCommand):
    help = "POST pending course-completion webhooks, retrying failures with backoff."

    def handle(self, *args, **options):
        sent, failed = delivery.send_webhooks()
        self.stdout.write(f"completion webhooks: {sent} sent, {failed} gave up")
