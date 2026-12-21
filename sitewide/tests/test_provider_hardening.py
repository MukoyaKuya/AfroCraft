from unittest.mock import Mock, patch

from django.test import SimpleTestCase, override_settings

from payments.providers.mpesa import MpesaService


class MpesaProviderHardeningTests(SimpleTestCase):
    @override_settings(DEBUG=False, MPESA_REQUEST_TIMEOUT=3.5)
    @patch.dict(
        "os.environ",
        {
            "MPESA_ENVIRONMENT": "production",
            "MPESA_CONSUMER_KEY": "consumer",
            "MPESA_CONSUMER_SECRET": "secret",
            "MPESA_PASSKEY": "passkey",
            "MPESA_SHORTCODE": "123456",
            "MPESA_CALLBACK_URL": "https://ujuzi.com/webhooks/mpesa/appointment/",
            "MPESA_MOCK_ENABLED": "False",
        },
        clear=False,
    )
    @patch("payments.providers.mpesa.requests.get")
    def test_access_token_request_uses_configured_timeout(self, get_mock):
        response = Mock(status_code=200)
        response.json.return_value = {"access_token": "token"}
        get_mock.return_value = response

        token = MpesaService().get_access_token()

        self.assertEqual(token, "token")
        self.assertEqual(get_mock.call_args.kwargs["timeout"], 3.5)

    @override_settings(DEBUG=False, MPESA_REQUEST_TIMEOUT=4.0)
    @patch.dict(
        "os.environ",
        {
            "MPESA_ENVIRONMENT": "production",
            "MPESA_CONSUMER_KEY": "consumer",
            "MPESA_CONSUMER_SECRET": "secret",
            "MPESA_PASSKEY": "passkey",
            "MPESA_SHORTCODE": "123456",
            "MPESA_CALLBACK_URL": "https://ujuzi.com/webhooks/mpesa/appointment/",
            "MPESA_MOCK_ENABLED": "False",
        },
        clear=False,
    )
    @patch("payments.providers.mpesa.requests.post")
    @patch.object(MpesaService, "get_access_token", return_value="token")
    def test_stk_push_request_uses_configured_timeout(self, _token_mock, post_mock):
        response = Mock()
        response.json.return_value = {"ResponseCode": "0"}
        post_mock.return_value = response

        result = MpesaService().stk_push("254700000000", 100)

        self.assertEqual(result["ResponseCode"], "0")
        self.assertEqual(post_mock.call_args.kwargs["timeout"], 4.0)
