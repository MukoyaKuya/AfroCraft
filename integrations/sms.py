import logging

import requests
from django.conf import settings

from common.network_security import validate_outbound_url

logger = logging.getLogger(__name__)


class SMSService:
    """
    SMS gateway integration for Ujuzi.Space.

    Africa's Talking is the default provider. Missing credentials degrade to
    logged no-op behavior so local development and tests do not send messages.
    """

    def __init__(self):
        self.username = getattr(settings, "AT_USERNAME", "sandbox")
        self.api_key = getattr(settings, "AT_API_KEY", "")
        self.base_url = "https://api.africastalking.com/version1/messaging"

        if self.username == "sandbox":
            self.base_url = "https://api.sandbox.africastalking.com/version1/messaging"

    def send_sms(self, recipients, message):
        """
        Send SMS to a list of recipients.

        ``recipients`` should contain international-format phone numbers.
        """
        if not self.api_key:
            logger.warning("[SMS] API key missing. Logging message instead: To %s: %s", recipients, message)
            return False

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
            "apikey": self.api_key,
        }

        data = {
            "username": self.username,
            "to": ",".join(recipients),
            "message": message,
        }

        try:
            validate_outbound_url(self.base_url, label="Africa's Talking SMS")
            response = requests.post(self.base_url, headers=headers, data=data, timeout=10)
            response_data = response.json()

            if response.status_code == 201:
                logger.info("[SMS] Sent successfully to %s recipients.", len(recipients))
                return True

            logger.error("[SMS] Failed: %s", response_data)
            return False
        except Exception as exc:
            logger.error("[SMS] Exception: %s", exc)
            return False


sms_service = SMSService()
