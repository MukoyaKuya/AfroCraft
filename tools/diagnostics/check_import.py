import os

import django

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

try:
    from content.views import terms_view
    print(f"terms_view loaded: {terms_view}")

    from sitewide.views.health import health_check_view
    print(f"health_check_view loaded: {health_check_view}")

    from accounts.views import client_login_view
    print(f"client_login_view loaded: {client_login_view}")

except Exception as e:
    print(f"Error: {e}")
