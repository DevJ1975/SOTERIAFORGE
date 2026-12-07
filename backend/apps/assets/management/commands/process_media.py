from django.core.management.base import BaseCommand

from apps.assets import media, worker


class Command(BaseCommand):
    help = (
        "Convert up to --limit pending uploaded videos to web-safe MP4s with a poster frame "
        "(run periodically, like process_scorm; needs ffmpeg and the forge_media wheel)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=3)

    def handle(self, *args, limit, **options):
        if not media.available():
            self.stderr.write("forge_media is not installed; nothing processed.")
            return
        for asset in worker.run(limit):
            line = f"{asset.pk}: {asset.media_status}"
            self.stdout.write(f"{line} ({asset.media_error})" if asset.media_error else line)
