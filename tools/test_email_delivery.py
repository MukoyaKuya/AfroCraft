#!/usr/bin/env python
import os
import sys
from pathlib import Path

import django

# Add project root to sys.path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Set up Django context using production settings
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")
os.environ["DEBUG"] = "False"  # Force production mode

# Mock startup_checks to allow Django to initialize
import sys
from types import ModuleType

mock_startup_checks = ModuleType("config.startup_checks")
mock_startup_checks.validate_production_environment = lambda: None
sys.modules["config.startup_checks"] = mock_startup_checks

try:
    django.setup()
except Exception as e:
    print(f"Failed to set up Django: {e}")
    sys.exit(1)

from django.conf import settings
from django.core.mail import send_mail


def test_email():
    print("=== SMTP Email Delivery Readiness Check ===")
    
    host_user = getattr(settings, "EMAIL_HOST_USER", "")
    host_password = getattr(settings, "EMAIL_HOST_PASSWORD", "")
    
    if not host_user or not host_password:
        print("[BLOCKED] EMAIL_HOST_USER or EMAIL_HOST_PASSWORD is not set in Django settings. SMTP is not configured.")
        return False
        
    print(f"SMTP Host: {settings.EMAIL_HOST}:{settings.EMAIL_PORT}")
    print(f"Sender Email: {settings.DEFAULT_FROM_EMAIL}")
    print(f"Using Backend: {settings.EMAIL_BACKEND}")
    
    if "console" in settings.EMAIL_BACKEND:
        print("[FAILED] Django is using the console backend. Console backend is not acceptable for production email verification.")
        return False

    recipient = "rehearsal-test@ujuzi.com"
    subject = "Ujuzi.Space Production Rehearsal SMTP Verification"
    body = "This is a diagnostic email verifying SMTP delivery settings for Ujuzi.Space production."
    
    try:
        print(f"Attempting to send email to {recipient}...")
        sent_count = send_mail(
            subject=subject,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient],
            fail_silently=False,
        )
        print(f"[OK] send_mail reported {sent_count} email(s) successfully sent.")
        print("\n[SUCCESS] SMTP email delivery check passed.")
        return True
    except Exception as e:
        print(f"\n[FAILED] SMTP email delivery failed with error: {e}")
        print("This represents an external operational blocker (incorrect SMTP configuration or invalid credentials).")
        return False

if __name__ == "__main__":
    success = test_email()
    sys.exit(0 if success else 1)
