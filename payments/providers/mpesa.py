import base64
import json
import logging
import os
import uuid
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

import requests
from django.conf import settings

from common.network_security import validate_outbound_url

logger = logging.getLogger(__name__)


def _decode_response(response, operation):
    """Validate the HTTP response and return a JSON object without leaking provider bodies."""
    try:
        response.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError(f"M-Pesa {operation} request failed with HTTP {response.status_code}.") from exc

    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError(f"M-Pesa {operation} returned invalid JSON.") from exc
    if not isinstance(payload, dict):
        raise RuntimeError(f"M-Pesa {operation} returned an unexpected response format.")
    return payload


def parse_stk_callback(payload):
    """Return a validated STK callback object from the Daraja webhook envelope."""
    if not isinstance(payload, dict):
        return {}
    body = payload.get("Body")
    if not isinstance(body, dict):
        return {}
    callback = body.get("stkCallback")
    return callback if isinstance(callback, dict) else {}


def callback_metadata_value(callback, name, default=None):
    """Read one named value from Daraja's callback metadata list."""
    metadata = callback.get("CallbackMetadata", {})
    items = metadata.get("Item", []) if isinstance(metadata, dict) else []
    if not isinstance(items, list):
        return default
    for item in items:
        if isinstance(item, dict) and item.get("Name") == name:
            return item.get("Value", default)
    return default


def callback_succeeded(callback):
    """Normalize Daraja's success result code across integer and string payloads."""
    return str(callback.get("ResultCode")) == "0"


def callback_amount_matches(callback, expected_amount):
    """Compare callback money exactly, rejecting missing, malformed, and non-finite values."""
    value = callback_metadata_value(callback, "Amount")
    try:
        received = Decimal(str(value))
        expected = Decimal(str(expected_amount))
    except (InvalidOperation, TypeError, ValueError):
        return False
    return received.is_finite() and expected.is_finite() and received == expected


class MpesaService:
    """
    Safaricom Daraja/M-Pesa STK Push provider.

    This module is owned by the payments domain. Callers should import this
    service from ``payments.providers.mpesa`` rather than legacy core shims.
    """

    def __init__(self):
        mpesa_env = os.getenv("MPESA_ENVIRONMENT", "sandbox" if settings.DEBUG else "")
        if mpesa_env not in {"sandbox", "production"}:
            raise ValueError("MPESA_ENVIRONMENT must be either 'sandbox' or 'production'.")
        self.base_url = (
            "https://api.safaricom.co.ke"
            if mpesa_env == "production"
            else "https://sandbox.safaricom.co.ke"
        )
        self.consumer_key = os.getenv("MPESA_CONSUMER_KEY")
        self.consumer_secret = os.getenv("MPESA_CONSUMER_SECRET")
        self.passkey = os.getenv("MPESA_PASSKEY")
        self.shortcode = os.getenv("MPESA_SHORTCODE", "174379" if settings.DEBUG else "")
        self.callback_url = os.getenv("MPESA_CALLBACK_URL")
        self.environment = mpesa_env
        self.mock_enabled = settings.DEBUG and os.getenv("MPESA_MOCK_ENABLED", "True").lower() == "true"
        self.request_timeout = getattr(settings, "MPESA_REQUEST_TIMEOUT", 15.0)

        missing = []
        for key, value in [
            ("MPESA_CONSUMER_KEY", self.consumer_key),
            ("MPESA_CONSUMER_SECRET", self.consumer_secret),
            ("MPESA_PASSKEY", self.passkey),
            ("MPESA_SHORTCODE", self.shortcode),
            ("MPESA_ENVIRONMENT", self.environment),
            ("MPESA_CALLBACK_URL", self.callback_url),
        ]:
            if not value:
                missing.append(key)

        if missing and not self.mock_enabled:
            raise ValueError(
                "Missing required M-Pesa credentials in environment: "
                f"{', '.join(missing)}\n\n"
                "To fix:\n"
                "1. Set environment variables: MPESA_CONSUMER_KEY, MPESA_CONSUMER_SECRET, "
                "MPESA_PASSKEY, MPESA_CALLBACK_URL\n"
                "2. Or run: .\\setup_mpesa_dev.ps1 for development setup"
            )

    def get_access_token(self):
        """Authenticate with the Daraja API."""
        url = f"{self.base_url}/oauth/v1/generate?grant_type=client_credentials"
        validate_outbound_url(url, label="M-Pesa access token")
        response = requests.get(
            url,
            auth=(self.consumer_key, self.consumer_secret),
            timeout=self.request_timeout,
        )

        payload = _decode_response(response, "access-token")
        access_token = payload.get("access_token")
        if not access_token:
            raise RuntimeError("M-Pesa access-token response did not include an access token.")
        return access_token

    def generate_password(self):
        """Generate the Daraja STK password and timestamp."""
        timestamp = datetime.now(UTC).astimezone(ZoneInfo("Africa/Nairobi")).strftime("%Y%m%d%H%M%S")
        data_to_encode = f"{self.shortcode}{self.passkey}{timestamp}"
        encoded_string = base64.b64encode(data_to_encode.encode()).decode("utf-8")
        return encoded_string, timestamp

    def stk_push(
        self,
        phone_number,
        amount,
        account_reference=None,
        transaction_desc="Consultation Fee",
        callback_url=None,
    ):
        """Initiate an STK Push payment request."""
        if not isinstance(phone_number, str):
            raise ValueError("Phone number must be a string in Kenyan international format.")
        phone_number = phone_number.strip().replace("+", "")
        if phone_number.startswith("0"):
            phone_number = f"254{phone_number[1:]}"
        if len(phone_number) != 12 or not phone_number.startswith(("2547", "2541")) or not phone_number.isdigit():
            raise ValueError("Phone number must be a valid Kenyan M-Pesa number, such as 254712345678.")

        try:
            decimal_amount = Decimal(str(amount))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("Invalid amount format. Must be a number.") from None
        if not decimal_amount.is_finite() or decimal_amount != decimal_amount.to_integral_value():
            raise ValueError("Amount must be a finite whole number of Kenyan shillings.")
        amount = int(decimal_amount)

        if amount < 10 or amount > 10000000:
            raise ValueError("Amount must be between 10 and 10,000,000 KES.")

        if self.mock_enabled:
            checkout_id = f"DEV-{uuid.uuid4().hex[:20].upper()}"
            logger.info(
                "Simulated M-Pesa STK push in DEBUG mode for %s (%s KES)",
                phone_number,
                amount,
            )
            return {
                "MerchantRequestID": f"DEV-MERCHANT-{uuid.uuid4().hex[:12].upper()}",
                "CheckoutRequestID": checkout_id,
                "ResponseCode": "0",
                "ResponseDescription": "Development payment simulated successfully",
                "CustomerMessage": "Development payment simulated successfully",
                "MockMode": True,
            }

        try:
            access_token = self.get_access_token()
            password, timestamp = self.generate_password()

            headers = {
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            }

            payload = {
                "BusinessShortCode": self.shortcode,
                "Password": password,
                "Timestamp": timestamp,
                "TransactionType": "CustomerPayBillOnline",
                "Amount": amount,
                "PartyA": phone_number,
                "PartyB": self.shortcode,
                "PhoneNumber": phone_number,
                "CallBackURL": callback_url or self.callback_url,
                "AccountReference": account_reference or settings.PLATFORM_NAME,
                "TransactionDesc": transaction_desc,
            }

            url = f"{self.base_url}/mpesa/stkpush/v1/processrequest"
            validate_outbound_url(url, label="M-Pesa STK push")
            response = requests.post(
                url,
                headers=headers,
                json=payload,
                timeout=self.request_timeout,
            )

            return _decode_response(response, "STK push")

        except Exception as exc:
            logger.critical("M-Pesa API failure: %s", exc)
            raise Exception("M-Pesa API call failed. Mock responses are not allowed.") from exc

    def stk_push_query(self, checkout_request_id):
        """Query the status of an initiated STK Push transaction."""
        if not checkout_request_id:
            raise ValueError("CheckoutRequestID is required for status query.")

        if self.mock_enabled:
            logger.info("Simulated M-Pesa STK push query in DEBUG mode for %s", checkout_request_id)
            return {
                "ResponseCode": "0",
                "ResultCode": "0",
                "ResultDesc": "Simulated query success",
                "CheckoutRequestID": checkout_request_id,
                "MockMode": True,
            }

        try:
            access_token = self.get_access_token()
            password, timestamp = self.generate_password()

            headers = {
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            }

            payload = {
                "BusinessShortCode": self.shortcode,
                "Password": password,
                "Timestamp": timestamp,
                "CheckoutRequestID": checkout_request_id,
            }

            url = f"{self.base_url}/mpesa/stkpushquery/v1/query"
            validate_outbound_url(url, label="M-Pesa STK query")
            response = requests.post(
                url,
                headers=headers,
                json=payload,
                timeout=self.request_timeout,
            )

            return _decode_response(response, "STK query")
        except Exception as exc:
            logger.critical("M-Pesa STK query API failure: %s", exc)
            raise Exception("M-Pesa STK query API call failed.") from exc


def _verify_mpesa_callback(request):
    """
    Verify callback state with Daraja's authenticated STK query API.

    Daraja's callback payload does not carry a shared-secret HMAC header. A
    server-to-server query binds the callback's checkout ID and result code to
    the merchant's own Daraja account before any local settlement is allowed.
    """
    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError, TypeError):
        return False

    callback = parse_stk_callback(payload)
    checkout_request_id = callback.get("CheckoutRequestID")
    callback_result_code = callback.get("ResultCode")
    if not checkout_request_id or callback_result_code is None:
        return False

    # Local simulation cannot query Safaricom. Production always verifies
    # callbacks against Daraja using merchant credentials.
    if settings.DEBUG and os.getenv("MPESA_MOCK_ENABLED", "True").lower() in {"1", "true", "yes", "on"}:
        request.mpesa_verified_callback = callback
        return True

    try:
        query = MpesaService().stk_push_query(checkout_request_id)
    except Exception:
        request.mpesa_verification_unavailable = True
        logger.exception("Daraja status query failed for checkout_request_id=%s", checkout_request_id)
        return False

    response_code = str(query.get("ResponseCode", ""))
    queried_checkout_id = query.get("CheckoutRequestID")
    query_result_code = query.get("ResultCode")
    if response_code != "0" or query_result_code is None:
        request.mpesa_verification_unavailable = True
        logger.warning("Daraja status is not ready for checkout_request_id=%s", checkout_request_id)
        return False
    if (
        (queried_checkout_id and queried_checkout_id != checkout_request_id)
        or str(query_result_code) != str(callback_result_code)
    ):
        logger.warning("Callback did not match Daraja status for checkout_request_id=%s", checkout_request_id)
        return False

    request.mpesa_verified_callback = callback
    request.mpesa_verified_query = query
    return True


verify_mpesa_callback = _verify_mpesa_callback
