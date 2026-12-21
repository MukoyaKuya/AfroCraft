import os
import unittest
from unittest.mock import MagicMock, patch

import requests
from requests.auth import HTTPBasicAuth

API_URL = "https://sandbox.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials"


def fetch_mpesa_token(consumer_key, consumer_secret, timeout=10):
    """Fetch an access token from M-Pesa OAuth endpoint. Raises ValueError if keys are missing.

    This function performs a simple HTTP GET using basic auth and is easy to mock in tests.
    """
    if not consumer_key or not consumer_secret:
        raise ValueError("MPESA_CONSUMER_KEY and MPESA_CONSUMER_SECRET are required")

    r = requests.get(API_URL, auth=HTTPBasicAuth(consumer_key, consumer_secret), timeout=timeout)
    return r


class MpesaKeyTests(unittest.TestCase):
    @patch('requests.get')
    def test_fetch_token_success(self, mock_get):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_get.return_value = mock_resp

        resp = fetch_mpesa_token('ck', 'cs')
        self.assertEqual(resp.status_code, 200)
        mock_get.assert_called_once()
        # verify the request was made to the expected URL and with HTTPBasicAuth
        called_args, called_kwargs = mock_get.call_args
        self.assertIn(API_URL, called_args)
        self.assertIsInstance(called_kwargs.get('auth'), HTTPBasicAuth)

    def test_missing_env_raises(self):
        with self.assertRaises(ValueError):
            fetch_mpesa_token(None, None)


if __name__ == '__main__':
    # Allow manual script execution without affecting test discovery
    consumer_key = os.getenv('MPESA_CONSUMER_KEY')
    consumer_secret = os.getenv('MPESA_CONSUMER_SECRET')

    if not consumer_key or not consumer_secret:
        print("Set MPESA_CONSUMER_KEY and MPESA_CONSUMER_SECRET in your environment to run this script.")
    else:
        try:
            r = fetch_mpesa_token(consumer_key, consumer_secret)
            print(f"Status Code: {r.status_code}")
            print("Response received. (Tokens and secrets are not printed.)")
        except Exception as e:
            print(f"Error: {e}")
