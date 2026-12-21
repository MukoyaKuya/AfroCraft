
import os
import sys

import django

sys.path.append(r'c:\Users\Little Human\Desktop\Ujuzi.Space')
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
django.setup()

from users.models import User


def check_users():
    print(f"Total Users: {User.objects.count()}")
    for u in User.objects.all():
        print(f"- {u.username} (Role: {u.role})")

if __name__ == "__main__":
    check_users()
