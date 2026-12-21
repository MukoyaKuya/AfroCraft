"""
Create a superuser for production
"""
import os

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

from users.models import User

# Create superuser
username = "admin"
email = "admin@ujuzi.com"
password = os.getenv('SUPERUSER_PASSWORD')
if not password:
    print("Set SUPERUSER_PASSWORD environment variable before running this script.")
    raise SystemExit(1)

if not User.objects.filter(username=username).exists():
    user = User.objects.create_superuser(
        username=username,
        email=email,
        password=password
    )
    user.user_type = 'client'
    user.phone_number = "+254700000000"
    user.save()
    print("✅ Superuser created!")
    print(f"   Username: {username}")
    print(f"   Email: {email}")
    print("   Password: <hidden> (set by env)")
    print("\n🔐 Please change the password after first login!")
else:
    print(f"⚠️  Superuser '{username}' already exists")
