import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Ensure superuser exists'

    def handle(self, *args, **options):
        User = get_user_model()
        username = os.getenv('DJANGO_SUPERUSER_USERNAME', 'Mwenyekiti')
        email = os.getenv('DJANGO_SUPERUSER_EMAIL', 'mwenyekiti@ujuzi.com')
        password = os.getenv('DJANGO_SUPERUSER_PASSWORD') or os.getenv('SUPERUSER_PASSWORD')
        
        if not User.objects.filter(username=username).exists():
            if not password:
                raise CommandError(
                    'DJANGO_SUPERUSER_PASSWORD or SUPERUSER_PASSWORD must be set to create a superuser.'
                )

            User.objects.create_superuser(
                username=username,
                email=email,
                password=password
            )
            self.stdout.write(self.style.SUCCESS(f'Superuser "{username}" created successfully'))
        else:
            self.stdout.write(self.style.SUCCESS(f'Superuser "{username}" already exists'))
