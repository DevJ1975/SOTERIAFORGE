"""Delete expired sign-in material and run the other retention jobs (SOC 2 C1.2).

Run daily (Railway cron service: `python manage.py purge_expired`). Each step reports
what it removed, so the cron log is the evidence that disposal runs.

- Refresh tokens, emailed links and emailed sign-in codes past expiry (kept 30 days
  for investigations).
- Expired Django sessions (the MCP sign-in page) and OAuth tokens.
- Coach exchanges past COACH_LOG_RETENTION_DAYS (purge_coach_log).
- Outgoing email log rows past EMAIL_LOG_RETENTION_DAYS (bodies are already gone).
- Error log entries past ERROR_LOG_RETENTION_DAYS.
"""

from datetime import timedelta

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import (
    EmailSignInCode,
    MfaFactor,
    OneTimeToken,
    PasskeyChallenge,
    RefreshToken,
)
from apps.errorlog.models import ErrorEvent
from apps.mailer.models import OutboundEmail
from apps.tenants import rls


class Command(BaseCommand):
    help = "Delete expired tokens, sessions and other data past its retention period."

    def add_arguments(self, parser):
        parser.add_argument(
            "--grace-days",
            type=int,
            default=settings.AUTH_EXPIRED_TOKEN_GRACE_DAYS,
            help="Keep expired tokens this long for incident investigations.",
        )

    def handle(self, *args, grace_days: int, **options):
        cutoff = timezone.now() - timedelta(days=max(0, grace_days))
        with rls.bypass():
            refresh, _ = RefreshToken.objects.filter(
                Q(expires_at__lt=cutoff) | Q(revoked_at__lt=cutoff)
            ).delete()
            links, _ = OneTimeToken.objects.filter(expires_at__lt=cutoff).delete()
            codes, _ = EmailSignInCode.objects.filter(expires_at__lt=cutoff).delete()
            # Passkey challenges live five minutes; nothing needs them after that.
            challenges, _ = PasskeyChallenge.objects.filter(expires_at__lt=timezone.now()).delete()
            # Enrolment started but never finished.
            stale_mfa, _ = MfaFactor.objects.filter(
                confirmed_at__isnull=True, created_at__lt=cutoff
            ).delete()
            mail_cutoff = timezone.now() - timedelta(days=settings.EMAIL_LOG_RETENTION_DAYS)
            # Queued rows stay until they are sent or given up on.
            emails, _ = (
                OutboundEmail.objects.filter(created_at__lt=mail_cutoff)
                .exclude(status=OutboundEmail.Status.QUEUED)
                .delete()
            )
        self.stdout.write(f"Deleted {emails} outgoing email log rows")
        self.stdout.write(f"Deleted {refresh} refresh tokens and {links} emailed links")
        self.stdout.write(f"Deleted {codes} emailed sign-in codes")
        self.stdout.write(f"Deleted {challenges} passkey challenges")
        self.stdout.write(f"Deleted {stale_mfa} unfinished authenticator enrolments")
        call_command("clearsessions", stdout=self.stdout)
        self.stdout.write("Cleared expired sessions")
        call_command("cleartokens", stdout=self.stdout)
        self.stdout.write("Cleared expired OAuth tokens")
        call_command("purge_coach_log", stdout=self.stdout)
        error_cutoff = timezone.now() - timedelta(days=max(1, settings.ERROR_LOG_RETENTION_DAYS))
        with rls.bypass():
            errors, _ = ErrorEvent.objects.filter(occurred_at__lt=error_cutoff).delete()
        self.stdout.write(f"Deleted {errors} error log entries")
