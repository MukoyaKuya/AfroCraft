"""
Quick tests for Phase 1 security fixes.
Run with: python manage.py test sitewide.tests.test_security_phase1
"""

import io

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image
from pypdf import PdfWriter

from common.file_validators import validate_document_file, validate_image_file


def _valid_jpeg_bytes():
    output = io.BytesIO()
    Image.new("RGB", (2, 2), color=(241, 90, 36)).save(output, format="JPEG")
    return output.getvalue()


def _valid_pdf_bytes():
    output = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.write(output)
    return output.getvalue()

class FileValidationTests(TestCase):
    """Test enhanced file upload validation"""
    
    def test_valid_jpeg_accepted(self):
        """Valid JPEG with correct magic bytes should be accepted"""
        jpeg_data = _valid_jpeg_bytes()
        valid_jpeg = SimpleUploadedFile(
            "test.jpg",
            jpeg_data,
            content_type="image/jpeg"
        )
        
        try:
            validate_image_file(valid_jpeg)
        except ValidationError:
            self.fail("Valid JPEG was rejected")
    
    def test_fake_jpeg_rejected(self):
        """File with .jpg extension but wrong content should be rejected"""
        # Not a real JPEG
        fake_jpeg = SimpleUploadedFile(
            "malware.jpg",
            b'This is not a JPEG file',
            content_type="image/jpeg"
        )
        
        with self.assertRaises(ValidationError) as cm:
            validate_image_file(fake_jpeg)
        
        self.assertIn('spoofing', str(cm.exception).lower())
    
    def test_oversized_image_rejected(self):
        """Image larger than 5MB should be rejected"""
        # Create 6MB fake image
        large_data = b'\xFF\xD8\xFF\xE0' + b'0' * (6 * 1024 * 1024)
        large_file = SimpleUploadedFile(
            "large.jpg",
            large_data,
            content_type="image/jpeg"
        )
        
        with self.assertRaises(ValidationError) as cm:
            validate_image_file(large_file)
        
        self.assertIn('exceed', str(cm.exception).lower())
    
    def test_valid_pdf_accepted(self):
        """Valid PDF with correct magic bytes should be accepted"""
        # PDF magic bytes
        pdf_data = _valid_pdf_bytes()
        valid_pdf = SimpleUploadedFile(
            "document.pdf",
            pdf_data,
            content_type="application/pdf"
        )
        
        try:
            validate_document_file(valid_pdf)
        except ValidationError:
            self.fail("Valid PDF was rejected")
    
    def test_fake_pdf_rejected(self):
        """File with .pdf extension but wrong content should be rejected"""
        fake_pdf = SimpleUploadedFile(
            "malware.pdf",
            b'This is not a PDF',
            content_type="application/pdf"
        )
        
        with self.assertRaises(ValidationError) as cm:
            validate_document_file(fake_pdf)
        
        self.assertIn('spoofing', str(cm.exception).lower())


class CallbackSecurityTests(TestCase):
    """Test M-Pesa callback security (basic structural tests)"""
    
    def test_verify_callback_function_exists(self):
        """Ensure _verify_mpesa_callback function exists"""
        from payments.providers.mpesa import _verify_mpesa_callback
        self.assertTrue(callable(_verify_mpesa_callback))
    
    @override_settings(DEBUG=False)
    def test_callback_verification_in_production(self):
        """In production mode, callbacks without secret should fail"""
        import os

        from django.test import RequestFactory

        from payments.providers.mpesa import _verify_mpesa_callback


        # Temporarily remove MPESA_CALLBACK_SECRET
        old_secret = os.environ.get('MPESA_CALLBACK_SECRET')
        if 'MPESA_CALLBACK_SECRET' in os.environ:
            del os.environ['MPESA_CALLBACK_SECRET']

        factory = RequestFactory()
        # Pass body correctly through the factory — body is set via `data` arg
        request = factory.post(
            '/callback/',
            data=b'{}',
            content_type='application/json'
        )

        # Should return False (reject callback) because no secret in prod
        result = _verify_mpesa_callback(request)
        self.assertFalse(result)

        # Restore
        if old_secret:
            os.environ['MPESA_CALLBACK_SECRET'] = old_secret


class ProductionValidationTests(TestCase):
    """Test production environment validation"""
    
    def test_validation_function_exists(self):
        """Ensure validate_production_environment function exists"""
        from config.startup_checks import validate_production_environment
        self.assertTrue(callable(validate_production_environment))
    
    @override_settings(DEBUG=True)
    def test_validation_skipped_in_debug(self):
        """Validation should skip when DEBUG=True"""
        from config.startup_checks import validate_production_environment
        
        # Should not raise any errors in DEBUG mode
        try:
            validate_production_environment()
        except Exception as e:
            self.fail(f"Validation raised exception in DEBUG mode: {e}")


class RateLimitingTests(TestCase):
    """Test rate limiting decorator"""
    
    def test_safe_ratelimit_decorator_exists(self):
        """Ensure safe_ratelimit decorator exists"""
        from common.decorators import safe_ratelimit
        self.assertTrue(callable(safe_ratelimit))
    
    @override_settings(DEBUG=True)
    def test_ratelimit_disabled_in_debug(self):
        """Rate limiting should be disabled in DEBUG mode"""
        from django.http import HttpResponse
        from django.test import RequestFactory

        from common.decorators import safe_ratelimit
        
        @safe_ratelimit(key='ip', rate='1/m')
        def test_view(request):
            return HttpResponse("OK")
        
        factory = RequestFactory()
        
        # Should allow unlimited requests in DEBUG mode
        for _ in range(10):
            request = factory.post('/')
            response = test_view(request)
            self.assertEqual(response.status_code, 200)
