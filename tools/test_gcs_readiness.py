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
os.environ["DEBUG"] = "False"  # Force production mode for storage selection

# Mock startup_checks to allow Django to initialize in production settings mode
# even if some environment variables are missing for other services.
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
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage


def test_gcs():
    print("=== Google Cloud Storage (GCS) Readiness Check ===")
    
    bucket_name = getattr(settings, "GS_BUCKET_NAME", "")
    if not bucket_name:
        print("[BLOCKED] GS_BUCKET_NAME is not set in Django settings. GCS is not active.")
        return False
        
    print(f"Target Bucket: {bucket_name}")
    print(f"Using storage backend: {settings.STORAGES['default']['BACKEND']}")
    
    if "GoogleCloudStorage" not in settings.STORAGES['default']['BACKEND']:
        print("[BLOCKED] Django is not configured to use GoogleCloudStorage backend. Ensure GS_BUCKET_NAME is set and DEBUG is False.")
        return False

    try:
        from storages.backends.gcloud import GoogleCloudStorage  # noqa: F401
    except ImportError:
        print("[FAILED] django-storages[google] package is not installed or importable.")
        return False

    test_file_path = "rehearsal_readiness_test.txt"
    test_content = b"Ujuzi.Space Production Rehearsal GCS Read/Write Proof"
    
    try:
        # 1. Test Write
        print(f"Attempting to write private file: '{test_file_path}'...")
        path = default_storage.save(test_file_path, ContentFile(test_content))
        print(f"[OK] File written successfully to path: {path}")
        
        # 2. Test Exist & Read
        if default_storage.exists(test_file_path):
            print("[OK] File exists check passed.")
            with default_storage.open(test_file_path, "rb") as f:
                read_content = f.read()
                if read_content == test_content:
                    print("[OK] File read verification passed. Content matches.")
                else:
                    print(f"[FAILED] Read content mismatch! Expected {test_content}, got {read_content}")
                    return False
        else:
            print("[FAILED] File exists check failed after saving.")
            return False

        # 3. Test Signed URL Generation
        print("Generating signed URL for private access...")
        url = default_storage.url(test_file_path)
        print(f"[OK] Signed URL generated successfully:\n     {url}")
        if "GoogleAccessId=" in url or "signature=" in url or "x-goog-signature=" in url:
            print("[OK] URL contains query parameters verifying signature authentication.")
        else:
            print("[WARNING] URL does not seem to contain query-string signature parameters. Check GS_QUERYSTRING_AUTH setting.")

        # 4. Test Delete
        print("Attempting to delete test file...")
        default_storage.delete(test_file_path)
        if not default_storage.exists(test_file_path):
            print("[OK] Test file deleted successfully.")
        else:
            print("[WARNING] Test file still exists after deletion attempt.")
            
        print("\n[SUCCESS] GCS read, write, signed URL generation, and delete operations passed.")
        return True

    except Exception as e:
        print(f"\n[FAILED] GCS operations failed with error: {e}")
        print("This represents an external operational blocker (missing credentials or bucket permissions).")
        return False

if __name__ == "__main__":
    success = test_gcs()
    sys.exit(0 if success else 1)
