"""Check the Zoom set-up for Forge Engage without starting a class.

    python manage.py zoom_check

Confirms the provider setting, that every Zoom variable is present (names only, never
values), that the Server-to-Server app can get a token, that each host user's ZAK can
be read (scope `user:read:zak:admin`, and the user exists), and that a Meeting SDK
signature can be made. It creates no meeting. Exit code 1 when anything fails.
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.engage import zoom

VARIABLES = (
    "ZOOM_ACCOUNT_ID",
    "ZOOM_S2S_CLIENT_ID",
    "ZOOM_S2S_CLIENT_SECRET",
    "ZOOM_SDK_CLIENT_ID",
    "ZOOM_SDK_CLIENT_SECRET",
)


class Command(BaseCommand):
    help = "Check the Zoom live-class set-up (creates no meeting)."

    def handle(self, *args, **options):
        problems = []
        ok = self.style.SUCCESS("ok")

        provider = settings.ENGAGE_VIDEO_PROVIDER
        if provider == "zoom":
            self.stdout.write(f"ENGAGE_VIDEO_PROVIDER = zoom ... {ok}")
        else:
            self.stdout.write(
                f"ENGAGE_VIDEO_PROVIDER = {provider}: classes use LiveKit until it is set to zoom"
            )

        missing = [name for name in VARIABLES if not getattr(settings, name)]
        for name in VARIABLES:
            self.stdout.write(f"{name} ... {'missing' if name in missing else 'set'}")
        if missing:
            raise CommandError(f"Set these on the API service first: {', '.join(missing)}")

        try:
            zoom.reset_token_cache()
            zoom.access_token()
            self.stdout.write(f"Server-to-Server OAuth token ... {ok}")
        except zoom.ZoomUnavailable:
            raise CommandError(
                "Zoom refused the Server-to-Server credentials. Check the Account ID, "
                "Client ID and Secret, and that the app is activated."
            ) from None

        hosts = zoom.hosts()
        if hosts == ["me"]:
            self.stdout.write(
                self.style.WARNING(
                    "ZOOM_HOST_USER is not set: classes are hosted by the user who created "
                    "the Server-to-Server app."
                )
            )
        for host in hosts:
            try:
                zoom.host_zak(host)
                self.stdout.write(f"Host {host}: ZAK readable ... {ok}")
            except zoom.ZoomUnavailable:
                problems.append(host)
                self.stdout.write(
                    self.style.ERROR(
                        f"Host {host}: Zoom refused the ZAK. Check the user exists on this "
                        "account and the app has the user:read:zak:admin scope."
                    )
                )

        zoom.signature("1234567890", 0)
        self.stdout.write(f"Meeting SDK signature ... {ok}")
        self.stdout.write(
            f"{len(hosts)} host user(s): up to {len(hosts)} Zoom class(es) at the same time."
        )
        if problems:
            raise CommandError(f"{len(problems)} host user(s) failed the check.")
        self.stdout.write(self.style.SUCCESS("Zoom is ready for live classes."))
