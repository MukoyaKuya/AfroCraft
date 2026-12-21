from pathlib import Path

from django.test import SimpleTestCase

from tools.scan_secrets import scan_text


class SecretScannerTests(SimpleTestCase):
    def test_detects_committed_provider_key(self):
        findings = scan_text(
            Path("example.env"),
            "GEMINI_API_KEY=AIzaSyA1234567890abcdefghijklmnopqrstuvwxyz\n",  # allow-secret
        )

        self.assertTrue(findings)
        self.assertIn("Google API key", {finding.reason for finding in findings})

    def test_allows_placeholders_and_runtime_lookups(self):
        text = "\n".join(
            [
                "SECRET_KEY=replace-with-a-strong-secret",
                "DATABASE_URL=postgresql://USER:PASSWORD@HOST:5432/DB_NAME",
                "SECRET_KEY = os.getenv('SECRET_KEY')",
                "password = forms.CharField(widget=forms.PasswordInput)",
            ]
        )

        self.assertEqual(scan_text(Path("example.env"), text), [])
