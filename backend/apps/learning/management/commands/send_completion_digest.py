"""Email HR the daily digest of course completions (daily job)."""

from django.core.management.base import BaseCommand

from apps.learning import delivery


class Command(BaseCommand):
    help = "Email each tenant's HR list the completions not yet reported (daily mode)."

    def handle(self, *args, **options):
        count = delivery.send_digests()
        self.stdout.write(f"completion digest: {count} completion(s) reported")
