"""
Test key URLs for errors without browser.
"""
import os
import sys
from pathlib import Path

import django

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

from django.contrib.auth import get_user_model
from django.test import Client

User = get_user_model()

# Create test client
client = Client(HTTP_HOST='127.0.0.1')

# Key URLs to test
test_urls = [
    ('/', 'Homepage'),
    ('/skill-hub/', 'SkillHub'),
    ('/client/login/', 'Client Login'),
    ('/creator/login/', 'Creator Login'),
    ('/jobs/', 'Jobs List'),
    ('/creators/', 'Creators List'),
    ('/articles/', 'Articles'),
    ('/qa/', 'Q&A Forum'),
]

print("=" * 60)
print("TESTING KEY URLS")
print("=" * 60)

errors_found = []

for url, name in test_urls:
    try:
        response = client.get(url, follow=True)
        status = response.status_code

        if status == 200:
            print(f"[OK] {name:20} {url:30} Status: {status}")
        elif status in [301, 302]:
            redirect_url = response.redirect_chain[-1][0] if response.redirect_chain else 'unknown'
            print(f"[REDIRECT] {name:20} {url:30} -> {redirect_url}")
        elif status == 404:
            print(f"[404] {name:20} {url:30} NOT FOUND")
            errors_found.append((url, name, 404, "Not Found"))
        elif status == 500:
            print(f"[500] {name:20} {url:30} SERVER ERROR")
            errors_found.append((url, name, 500, "Server Error"))
        else:
            print(f"[{status}] {name:20} {url:30}")

    except Exception as e:
        print(f"[ERROR] {name:20} {url:30} Exception: {str(e)[:50]}")
        errors_found.append((url, name, 'Exception', str(e)))

print("\n" + "=" * 60)
print("SUMMARY")
print("=" * 60)

if errors_found:
    print(f"\n[WARNING] Found {len(errors_found)} issues:")
    for url, name, status, msg in errors_found:
        print(f"  - {name} ({url}): {status} - {msg}")
else:
    print("\n[SUCCESS] All tested URLs are accessible!")
