from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from config.startup_checks import (
    find_missing_frontend_static_assets,
    iter_required_frontend_static_assets,
)


class Command(BaseCommand):
    help = "Validate the local static assets required before FRONTEND_ASSET_BUNDLE_READY=True."

    def add_arguments(self, parser):
        parser.add_argument(
            "--strict",
            action="store_true",
            help="Exit with an error if any required frontend asset is missing.",
        )

    def handle(self, *args, **options):
        required_assets = list(iter_required_frontend_static_assets())
        missing_assets = find_missing_frontend_static_assets()
        missing_paths = {path for _, path in missing_assets}

        self.stdout.write("Required frontend static assets:")
        for group, path in required_assets:
            marker = "missing" if path in missing_paths else "ok"
            self.stdout.write(f"  [{marker}] {group}: {path}")

        if not missing_assets:
            self.stdout.write(self.style.SUCCESS("All required frontend static assets are present."))
            return

        self.stdout.write(
            self.style.WARNING(
                f"{len(missing_assets)} required frontend static asset(s) are missing."
            )
        )
        self.stdout.write(
            "Keep FRONTEND_ASSET_BUNDLE_READY=False until these assets are pinned under static/vendor/."
        )

        if options["strict"] or getattr(settings, "FRONTEND_ASSET_BUNDLE_READY", False):
            raise CommandError("Required frontend static assets are missing.")
