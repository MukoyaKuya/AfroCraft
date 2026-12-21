#!/usr/bin/env python
import os
import sys

from dotenv import load_dotenv

# Try loading .env or .env.production if it exists
load_dotenv(".env.production")
load_dotenv(".env")

checks = {
    "MPESA_ENVIRONMENT": {
        "required": True,
        "validate": lambda v: v == "production",
        "desc": "Must be exactly 'production'"
    },
    "MPESA_SHORTCODE": {
        "required": True,
        "validate": lambda v: v != "174379" and len(v.strip()) > 0 and "replace-with" not in v,
        "desc": "Must be set and must not be sandbox shortcode 174379"
    },
    "MPESA_CALLBACK_URL": {
        "required": True,
        "validate": lambda v: v.startswith("https://"),
        "desc": "Must be a valid HTTPS URL"
    },
    "GS_BUCKET_NAME": {
        "required": True,
        "validate": lambda v: len(v.strip()) > 0 and "replace-with" not in v,
        "desc": "Must be set and not contain placeholders"
    },
    "EMAIL_HOST_PASSWORD": {
        "required": True,
        "validate": lambda v: len(v.strip()) > 0 and "replace-with" not in v,
        "desc": "Must be set and not contain placeholders"
    },
    "SENTRY_DSN": {
        "required": True,
        "validate": lambda v: len(v.strip()) > 0 and "example.com" not in v and "replace-with" not in v,
        "desc": "Must be set and not contain placeholders"
    },
    "CLAMAV_FAIL_CLOSED": {
        "required": True,
        "validate": lambda v: str(v).strip().lower() in ("true", "1", "yes", "on"),
        "desc": "Must be True (fail-closed)"
    }
}

passed = True
print("=== Staging/Production Secrets Parity Check ===")
for key, spec in checks.items():
    val = os.environ.get(key)
    if not val:
        print(f"{key:22}: [MISSING] - {spec['desc']}")
        passed = False
    else:
        # Redact the value for security
        redacted = val[:3] + "..." + val[-3:] if len(val) > 6 else "***"
        if "password" in key.lower() or "secret" in key.lower() or "key" in key.lower():
            redacted = "***"
        
        valid = spec["validate"](val)
        if valid:
            print(f"{key:22}: [OK] (Present: {redacted})")
        else:
            print(f"{key:22}: [INVALID] (Present: {redacted}) - {spec['desc']}")
            passed = False

if not passed:
    print("\n[WARNING] Staging/Production secrets checklist has missing or invalid values.")
    print("If you are running in a local environment without production secrets loaded, this is normal and acts as an external blocker.")
    sys.exit(1)
else:
    print("\n[SUCCESS] All staging/production secrets verified successfully.")
    sys.exit(0)
