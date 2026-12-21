import sys
from types import SimpleNamespace
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings

from common import virus_scanner
from common.file_validators import validate_antivirus


class FakeCleanClient:
    def ping(self):
        return True

    def scan_stream(self, _content):
        return None


class FakeInfectedClient:
    def ping(self):
        return True

    def scan_stream(self, _content):
        return {"stream": ("FOUND", "Eicar-Test-Signature")}


class FakeErrorClient:
    def ping(self):
        return True

    def scan_stream(self, _content):
        raise RuntimeError("scanner exploded")


class VirusScannerTests(SimpleTestCase):
    def setUp(self):
        virus_scanner._clamd_client = None
        virus_scanner._clamd_available = None
        virus_scanner._clamd_config = None

    @override_settings(CLAMAV_HOST="clamav", CLAMAV_PORT=3310, CLAMAV_USE_UNIX_SOCKET=False)
    def test_clamd_client_uses_configured_network_host_and_port(self):
        calls = []

        class FakeNetworkSocket:
            def __init__(self, host=None, port=None):
                calls.append((host, port))

            def ping(self):
                return True

        fake_pyclamd = SimpleNamespace(ClamdNetworkSocket=FakeNetworkSocket)

        with patch.dict(sys.modules, {"pyclamd": fake_pyclamd}):
            client = virus_scanner.get_clamd_client()

        self.assertIsNotNone(client)
        self.assertEqual(calls, [("clamav", 3310)])

    def test_scan_file_returns_clean_for_empty_clamd_result(self):
        with patch("common.virus_scanner.get_clamd_client", return_value=FakeCleanClient()):
            self.assertEqual(virus_scanner.scan_file_for_viruses(b"safe"), (True, "clean"))

    def test_scan_file_reports_detected_virus(self):
        with patch("common.virus_scanner.get_clamd_client", return_value=FakeInfectedClient()):
            self.assertEqual(
                virus_scanner.scan_file_for_viruses(b"bad"),
                (False, "infected: Eicar-Test-Signature"),
            )

    def test_scan_file_allows_caller_to_decide_when_scanner_unavailable(self):
        with patch("common.virus_scanner.get_clamd_client", return_value=None):
            self.assertEqual(
                virus_scanner.scan_file_for_viruses(b"unknown"),
                (True, "scanner_unavailable"),
            )

    def test_scan_file_allows_caller_to_decide_on_scan_error(self):
        with patch("common.virus_scanner.get_clamd_client", return_value=FakeErrorClient()):
            is_clean, result = virus_scanner.scan_file_for_viruses(b"unknown")

        self.assertTrue(is_clean)
        self.assertTrue(result.startswith("error:"))


class AntivirusValidatorTests(SimpleTestCase):
    def _upload(self):
        return SimpleUploadedFile("brief.pdf", b"%PDF-1.4\n", content_type="application/pdf")

    @override_settings(CLAMAV_FAIL_CLOSED=True, DEBUG=False)
    def test_validator_rejects_when_scanner_unavailable_and_fail_closed(self):
        with (
            patch("common.virus_scanner.scan_file_for_viruses", return_value=(True, "scanner_unavailable")),
            self.assertRaisesMessage(ValidationError, "Antivirus scanner is unavailable"),
        ):
            validate_antivirus(self._upload())

    @override_settings(CLAMAV_FAIL_CLOSED=True, DEBUG=False)
    def test_validator_rejects_scan_errors_when_fail_closed(self):
        with (
            patch("common.virus_scanner.scan_file_for_viruses", return_value=(True, "error: timeout")),
            self.assertRaisesMessage(ValidationError, "Antivirus scan failed"),
        ):
            validate_antivirus(self._upload())

    @override_settings(CLAMAV_FAIL_CLOSED=False, DEBUG=True)
    def test_validator_allows_scanner_unavailable_when_fail_open(self):
        with patch("common.virus_scanner.scan_file_for_viruses", return_value=(True, "scanner_unavailable")):
            validate_antivirus(self._upload())

    @override_settings(CLAMAV_FAIL_CLOSED=False, DEBUG=True)
    def test_validator_rejects_infected_files_even_when_fail_open(self):
        with (
            patch("common.virus_scanner.scan_file_for_viruses", return_value=(False, "infected: test")),
            self.assertRaisesMessage(ValidationError, "File failed antivirus scan"),
        ):
            validate_antivirus(self._upload())


class AsyncFileScannerTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model

        from documents.models import Document
        User = get_user_model()
        self.user = User.objects.create_user(username="testuser", email="test@example.com", password="pwd")
        self.doc = Document.objects.create(
            user=self.user,
            title="Test Doc",
            file=SimpleUploadedFile("test.pdf", b"%PDF-1.4\nclean content", content_type="application/pdf"),
            category=Document.Category.CONTRACT,
        )

    @patch("documents.tasks.process_vault_document.delay")
    @patch("common.file_validators.validate_antivirus")
    @patch("common.file_validators.sanitize_pdf_file", return_value=True)
    def test_async_scan_clean_dispatch(self, mock_sanitize, mock_validate, mock_process):
        from security.tasks import scan_and_sanitize_file_async

        res = scan_and_sanitize_file_async(
            "documents", "Document", self.doc.id, "file", follow_up_task="documents.tasks.process_vault_document"
        )
        self.assertEqual(res, "Scan clean")
        mock_sanitize.assert_called_once()
        mock_validate.assert_called_once()
        mock_process.assert_called_once_with(self.doc.id)

    @patch("common.file_validators.validate_antivirus", side_effect=ValidationError("Infected: Eicar"))
    @patch("common.file_validators.sanitize_pdf_file", return_value=False)
    def test_async_scan_infected_quarantine(self, mock_sanitize, mock_validate):
        from community.models import Notification
        from security.tasks import scan_and_sanitize_file_async

        res = scan_and_sanitize_file_async("documents", "Document", self.doc.id, "file")
        self.assertIn("Quarantined infected file", res)
        self.doc.refresh_from_db()
        self.assertIn("[QUARANTINED]", self.doc.description)
        self.assertFalse(bool(self.doc.file))
        self.assertTrue(Notification.objects.filter(recipient=self.user, title="Security Alert: File Quarantined").exists())
