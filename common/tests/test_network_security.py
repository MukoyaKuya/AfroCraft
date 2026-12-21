"""
Tests for SSRF protection — URL allowlist validation.
"""
from django.test import SimpleTestCase

from common.network_security import ALLOWED_OUTBOUND_HOSTS, validate_outbound_url


class ValidateOutboundURLTests(SimpleTestCase):
    """Verify the allowlist blocks unknown hosts and allows known ones."""

    def test_allowlist_has_entries(self):
        self.assertGreater(len(ALLOWED_OUTBOUND_HOSTS), 0)

    # ── Allowed hosts ───────────────────────────────────────────────────

    def test_allows_mpesa_production(self):
        validate_outbound_url("https://api.safaricom.co.ke/oauth/v1/generate")

    def test_allows_mpesa_sandbox(self):
        validate_outbound_url(
            "https://sandbox.safaricom.co.ke/mpesa/stkpush/v1/processrequest"
        )

    def test_allows_africas_talking_production(self):
        validate_outbound_url(
            "https://api.africastalking.com/version1/messaging"
        )

    def test_allows_africas_talking_sandbox(self):
        validate_outbound_url(
            "https://api.sandbox.africastalking.com/version1/messaging"
        )

    def test_allows_gemini_api(self):
        validate_outbound_url(
            "https://generativelanguage.googleapis.com/v1/models/"
        )

    def test_allows_groq_api(self):
        validate_outbound_url("https://api.groq.com/openai/v1/chat/completions")

    # ── Blocked hosts ───────────────────────────────────────────────────

    def test_blocks_http_to_external_host(self):
        with self.assertRaises(ValueError):
            validate_outbound_url("http://evil.com/payload")

    def test_blocks_unknown_https_host(self):
        with self.assertRaises(ValueError):
            validate_outbound_url("https://attacker-controlled.io/hook")

    def test_blocks_common_internal_ips(self):
        with self.assertRaises(ValueError):
            validate_outbound_url("https://169.254.169.254/latest/meta-data/")

    def test_blocks_localhost_http(self):
        with self.assertRaises(ValueError):
            validate_outbound_url("http://localhost:8080/secret")

    def test_blocks_empty_url(self):
        with self.assertRaises(ValueError):
            validate_outbound_url("")

    def test_blocks_malformed_url(self):
        with self.assertRaises(ValueError):
            validate_outbound_url("not-a-url")
