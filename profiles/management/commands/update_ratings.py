"""
Management command to update all creator ratings based on the new rating system.
Sets base rating of 2.0 with boosts for experience, completed jobs, and cases won.
"""
from django.core.management.base import BaseCommand

from profiles.models import CreatorProfile


class Command(BaseCommand):
    help = 'Update all creator ratings to the new rating system (base 2.0)'

    def handle(self, *args, **options):
        profiles = CreatorProfile.objects.all()
        updated_count = 0

        for profile in profiles:
            old_rating = profile.rating

            # Recalculate rating using the new method
            profile.recalculate_rating()

            new_rating = profile.rating
            self.stdout.write(
                f"Updated {profile.user.username}: {old_rating} -> {new_rating}"
            )
            updated_count += 1

        self.stdout.write(
            self.style.SUCCESS(f"\nSuccessfully updated {updated_count} creator ratings.")
        )
