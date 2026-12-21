import os
import time

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import connections
from django.db.utils import OperationalError


class Command(BaseCommand):
    help = 'Runs all startup tasks (migrations, superuser creation) in a single process'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Starting application bootstrap...'))
        
        # 1. Wait for Database (Optional but good for reliability)
        self.wait_for_db()

        # 2. Run Migrations
        if os.environ.get('SKIP_MIGRATIONS', 'False').lower() == 'true':
            self.stdout.write(self.style.WARNING('Skipping migrations (SKIP_MIGRATIONS=true)...'))
        else:
            self.stdout.write('Running migrations...')
            call_command('migrate', interactive=False)
            self.stdout.write(self.style.SUCCESS('Migrations complete.'))

        # 3. Ensure Superuser
        self.stdout.write('Checking superuser...')
        call_command('ensure_superuser')
        self.stdout.write(self.style.SUCCESS('Superuser check complete.'))
        
        self.stdout.write(self.style.SUCCESS('Bootstrap complete! Ready to launch server.'))

    def wait_for_db(self):
        """Wait for the database to be available."""
        self.stdout.write('Waiting for database...')
        db_conn = connections['default']
        retries = 0
        max_retries = 30
        
        while retries < max_retries:
            try:
                db_conn.cursor()
                self.stdout.write(self.style.SUCCESS('Database available!'))
                return
            except OperationalError:
                retries += 1
                self.stdout.write(f'Database unavailable, waiting 1 second... ({retries}/{max_retries})')
                time.sleep(1)
        
        self.stdout.write(self.style.ERROR('Database unavailable after 30 seconds!'))
