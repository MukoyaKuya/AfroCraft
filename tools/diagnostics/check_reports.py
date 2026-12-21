
import os
import sys

import django

# Set path to project root
sys.path.append(r'c:\Users\Little Human\Desktop\Ujuzi.Space')

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
django.setup()

from security.models import UserReport
from users.models import User


def check_and_create_report():
    print(f"Total Reports: {UserReport.objects.count()}")

    try:
        admin_user = User.objects.get(username='Mwenyesite')
        print(f"Found admin user: {admin_user.username}")

        # Create a dummy user if needed for reporting
        secondary_user = User.objects.exclude(id=admin_user.id).first()
        if not secondary_user:
            print("Creating dummy secondary user...")
            pw = os.getenv('SEED_USER_PASSWORD')
            if pw:
                secondary_user = User.objects.create_user(username='scammer_joe', email='joe@example.com', password=pw)
            else:
                secondary_user = User.objects.create_user(username='scammer_joe', email='joe@example.com', password=None)
                secondary_user.set_unusable_password()
                secondary_user.save()
                print('Warning: SEED_USER_PASSWORD not set; created dummy user without usable password')

        if UserReport.objects.count() == 0:
            print("No reports found. Creating a test report...")
            report = UserReport.objects.create(
                reporter=admin_user,
                reported_user=secondary_user,
                category=UserReport.Category.SCAM,
                description="Test report created by script to verify admin view.",
                status=UserReport.Status.PENDING
            )
            print(f"Created Report #{report.id}")
        else:
            print("Reports exist:")
            for r in UserReport.objects.all():
                print(f"- #{r.id}: {r.category} ({r.status}) by {r.reporter.username}")

    except User.DoesNotExist:
        print("Admin user 'Mwenyesite' not found! Creating it...")
        super_pwd = os.getenv('SUPERUSER_PASSWORD')
        if not super_pwd:
            print("Set SUPERUSER_PASSWORD environment variable before running this script to create admin user.")
            raise SystemExit(1) from None
        admin_user = User.objects.create_superuser('Mwenyesite', 'admin@ujuzi.com', super_pwd)
        print("Created superuser 'Mwenyesite'")
        # Rerun to create report
        check_and_create_report()

if __name__ == "__main__":
    check_and_create_report()
