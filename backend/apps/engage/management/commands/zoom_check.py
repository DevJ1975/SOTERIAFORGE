"""Check the Zoom settings for Forge Engage without starting a class.

    python manage.py zoom_check                  # credentials, scopes for ZAK, each host
    python manage.py zoom_check --test-meeting   # also create a meeting and end it

Prints what passed and what failed, by name. Never prints secrets, tokens or ZAKs.
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.engage import zoom

NAMES = (
    "ZOOM_ACCOUNT_ID",
    "ZOOM_S2S_CLIENT_ID",
    "ZOOM_S2S_CLIENT_SECRET",
    "ZOOM_SDK_CLIENT_ID",
    "ZOOM_SDK_CLIENT_SECRET",
)


class Command(BaseCommand):
    help = "Check the Zoom settings for Forge Engage (never prints secret values)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--test-meeting",
            action="store_true",
            help="Also create a meeting for the first host user, then end it.",
        )

    def handle(self, *args, **options):
        failed = False

        def ok(text):
            self.stdout.write(self.style.SUCCESS(f"  ok    {text}"))

        def bad(text):
            nonlocal failed
            failed = True
            self.stdout.write(self.style.ERROR(f"  FAIL  {text}"))

        self.stdout.write("Forge Engage on Zoom")
        provider = settings.ENGAGE_VIDEO_PROVIDER
        if provider == "zoom":
            ok("ENGAGE_VIDEO_PROVIDER is zoom")
        else:
            bad(f"ENGAGE_VIDEO_PROVIDER is {provider!r}: set it to zoom to use Zoom")

        missing = [name for name in NAMES if not getattr(settings, name)]
        for name in NAMES:
            (bad if name in missing else ok)(f"{name} is {'missing' if name in missing else 'set'}")
        if missing:
            raise CommandError("Zoom settings are incomplete; see the FAIL lines above.")

        hosts = zoom.host_users()
        if hosts == ["me"]:
            bad("ZOOM_HOST_USER is not set: classes would be hosted by the app's creator")
        else:
            ok(f"{len(hosts)} host user(s): {', '.join(hosts)} (one live class each)")

        zoom.reset_token_cache()
        try:
            zoom.access_token()
            ok("Server-to-Server app: token issued (account ID, client ID and secret match)")
        except zoom.ZoomUnavailable:
            bad("Server-to-Server app: no token. Check the three values and app activation")
            raise CommandError("Zoom refused the Server-to-Server credentials.") from None

        for host in hosts:
            try:
                zoom.host_zak(host)
                ok(f"host {host}: ZAK readable (scope user:read:zak:admin works, user exists)")
            except zoom.ZoomUnavailable:
                bad(f"host {host}: no ZAK. Check the user exists in this account and the scope")

        try:
            zoom.signature("1", 0)
            ok("Meeting SDK app: join signatures can be made")
        except Exception:  # noqa: BLE001  (any failure here is a configuration problem)
            bad("Meeting SDK app: could not sign a join token")

        if options["test_meeting"] and not failed:
            try:
                meeting = zoom.create_meeting("Forge Zoom check", hosts[0])
                ok(f"test meeting created for {hosts[0]} (scope meeting:write:meeting:admin)")
                zoom.end_meeting(meeting["number"])
                ok("test meeting ended (scope meeting:update:status:admin)")
            except zoom.ZoomUnavailable:
                bad("test meeting: Zoom refused. Check the meeting scopes on the S2S app")

        if failed:
            raise CommandError("Zoom check failed; see the FAIL lines above.")
        self.stdout.write(self.style.SUCCESS("Zoom is ready for live classes."))
