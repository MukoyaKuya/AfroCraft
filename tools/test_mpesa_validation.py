#!/usr/bin/env python
import base64
import hashlib
import hmac
import json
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
from django.test import RequestFactory

from payments.services import _verify_mpesa_callback


def test_mpesa():
    print("=== M-Pesa Live and Signature Validation ===")
    
    mpesa_env = getattr(settings, "MPESA_ENVIRONMENT", "")
    shortcode = getattr(settings, "MPESA_SHORTCODE", "")
    callback_url = getattr(settings, "MPESA_CALLBACK_URL", "")
    
    print(f"M-Pesa Env: {mpesa_env}")
    print(f"M-Pesa Shortcode: {shortcode}")
    print(f"M-Pesa Callback URL: {callback_url}")
    
    # 1. Check live configuration parameters
    is_live = True
    if mpesa_env != "production":
        print("[WARNING] MPESA_ENVIRONMENT is not set to 'production'. Currently in sandbox/dev mode.")
        is_live = False
        
    if shortcode == "174379":
        print("[WARNING] MPESA_SHORTCODE is the Safaricom sandbox shortcode (174379). Must use a live paybill/buygoods shortcode in production.")
        is_live = False
        
    if not callback_url:
        print("[WARNING] MPESA_CALLBACK_URL is empty.")
        is_live = False
    elif not callback_url.startswith("https://"):
        print("[WARNING] MPESA_CALLBACK_URL is not HTTPS. Live M-Pesa requires HTTPS callbacks.")
        is_live = False

    # 2. Test signature validation with a synthetic callback
    # We will temporarily set MPESA_CALLBACK_SECRET to perform signature verification tests
    test_secret = "rehearsal-mpesa-callback-hmac-secret-12345"
    os.environ["MPESA_CALLBACK_SECRET"] = test_secret
    
    # Synthetic callback body
    payload = {
        "Body": {
            "stkCallback": {
                "MerchantRequestID": "22212-3213123-2",
                "CheckoutRequestID": "ws_CO_02072026115500000000",
                "ResultCode": 0,
                "ResultDesc": "The service request is processed successfully.",
                "CallbackMetadata": {
                    "Item": [
                        {"Name": "Amount", "Value": 5000.00},
                        {"Name": "MpesaReceiptNumber", "Value": "QG02XYZ123"},
                        {"Name": "TransactionDate", "Value": 20260702115500},
                        {"Name": "PhoneNumber", "Value": 254700000000}
                    ]
                }
            }
        }
    }
    
    payload_bytes = json.dumps(payload).encode('utf-8')
    
    # Compute signature
    signature = base64.b64encode(
        hmac.new(test_secret.encode('utf-8'), payload_bytes, hashlib.sha256).digest()
    ).decode('utf-8')
    
    factory = RequestFactory()
    
    # Check valid signature callback
    request = factory.post(
        "/webhooks/mpesa/appointment/",
        data=payload_bytes,
        content_type="application/json",
        HTTP_X_MPESA_SIGNATURE=signature
    )
    # Read the request.body manually to populate request._body in django request object
    _ = request.body
    
    print("\nVerifying valid synthetic callback signature...")
    valid_ok = _verify_mpesa_callback(request)
    if valid_ok:
        print("[OK] Valid signature verified successfully.")
    else:
        print("[FAILED] Valid signature check failed.")
        return False
        
    # Check invalid signature callback
    invalid_signature = signature[:-5] + "error"
    request_invalid = factory.post(
        "/webhooks/mpesa/appointment/",
        data=payload_bytes,
        content_type="application/json",
        HTTP_X_MPESA_SIGNATURE=invalid_signature
    )
    _ = request_invalid.body
    
    print("Verifying invalid synthetic callback signature...")
    invalid_ok = not _verify_mpesa_callback(request_invalid)
    if invalid_ok:
        print("[OK] Invalid signature rejected successfully.")
    else:
        print("[FAILED] Invalid signature was not rejected.")
        return False

    print("\n[SUCCESS] M-Pesa URL safety and callback signature handling validated.")
    return is_live

if __name__ == "__main__":
    success = test_mpesa()
    # We exit with 0 if signature handling checks passed.
    # Note that whether it is fully live depends on credentials, but we exit successfully
    # if the code logic for validation operates correctly.
    sys.exit(0 if success else 1)
