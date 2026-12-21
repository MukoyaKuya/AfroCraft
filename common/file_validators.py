"""
Upload validators shared by Ujuzi.Space domain apps.

These functions validate file extensions, sizes, MIME types, magic bytes,
PDF safety, and optionally scan for viruses via the ClamAV daemon.
"""
import base64
import binascii
import io
import logging
import os
import re

from django.conf import settings
from django.core.exceptions import ValidationError

logger = logging.getLogger(__name__)

MAX_IMAGE_SIZE = 5 * 1024 * 1024
MAX_DOCUMENT_SIZE = 10 * 1024 * 1024
MAX_CV_SIZE = 5 * 1024 * 1024
MAX_VIDEO_SIZE = 50 * 1024 * 1024

IMAGE_MAGIC_BYTES = {
    b"\xFF\xD8\xFF": "JPEG",
    b"\x89PNG\r\n\x1a\n": "PNG",
    b"GIF87a": "GIF",
    b"GIF89a": "GIF",
    b"RIFF": "WEBP",
}

PDF_MAGIC_BYTES = b"%PDF-"


def validate_file_size(file, max_size):
    if file.size > max_size:
        max_mb = max_size / (1024 * 1024)
        raise ValidationError(f"File size cannot exceed {max_mb:.1f}MB")


def check_magic_bytes(file, expected_bytes_dict):
    file.seek(0)
    header = file.read(12)
    file.seek(0)

    return any(header.startswith(magic_bytes) for magic_bytes, _file_type in expected_bytes_dict.items())


def validate_image_file(file):
    from django.db.models.fields.files import FieldFile

    if isinstance(file, FieldFile):
        return

    ext = os.path.splitext(file.name)[1].lower()
    extension_formats = {
        ".jpg": ("JPEG", "image/jpeg"),
        ".jpeg": ("JPEG", "image/jpeg"),
        ".png": ("PNG", "image/png"),
        ".gif": ("GIF", "image/gif"),
        ".webp": ("WEBP", "image/webp"),
    }
    allowed_extensions = list(extension_formats)

    if ext not in allowed_extensions:
        raise ValidationError(f"Invalid file type. Allowed types: {', '.join(allowed_extensions)}")

    validate_file_size(file, MAX_IMAGE_SIZE)

    expected_format, expected_mime = extension_formats[ext]
    if (getattr(file, "content_type", "") or "").lower() != expected_mime:
        raise ValidationError("Invalid image MIME type. Please upload a valid image.")

    if not check_magic_bytes(file, IMAGE_MAGIC_BYTES):
        raise ValidationError("File content does not match its extension. Possible file spoofing attempt detected.")

    try:
        from PIL import Image, UnidentifiedImageError

        image = Image.open(file)
        if image.format != expected_format:
            raise ValidationError("Image content does not match the file extension.")
        if image.width * image.height > 40_000_000:
            raise ValidationError("Image dimensions are too large.")
        image.verify()
    except ValidationError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise ValidationError("File content is not a valid supported image.") from exc
    finally:
        file.seek(0)


def image_file_from_data_url(data_url, *, name):
    """Decode a bounded base64 image URL and run the same validation as uploads."""
    from django.core.files.uploadedfile import SimpleUploadedFile

    match = re.fullmatch(r"data:(image/(?:jpeg|png|gif|webp));base64,([A-Za-z0-9+/=]+)", data_url or "")
    if not match:
        raise ValidationError("Choose a valid JPEG, PNG, GIF, or WebP image.")

    encoded_content = match.group(2)
    max_encoded_size = ((MAX_IMAGE_SIZE + 2) // 3) * 4
    if len(encoded_content) > max_encoded_size:
        raise ValidationError("Image size cannot exceed 5.0MB.")

    try:
        content = base64.b64decode(encoded_content, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValidationError("Image data is malformed.") from exc
    if len(content) > MAX_IMAGE_SIZE:
        raise ValidationError("Image size cannot exceed 5.0MB.")

    mime_type = match.group(1)
    upload = SimpleUploadedFile(name, content, content_type=mime_type)
    validate_image_file(upload)
    return upload


def validate_antivirus(file):
    """
    Scan file content for viruses via the ClamAV daemon.

    Development is best-effort by default. Production should fail closed for
    uploaded documents unless CLAMAV_FAIL_CLOSED=False is explicitly configured.
    """
    from django.db.models.fields.files import FieldFile

    if isinstance(file, FieldFile):
        return

    try:
        from common.virus_scanner import scan_file_for_viruses

        file.seek(0)
        content = file.read()
        file.seek(0)

        is_clean, result = scan_file_for_viruses(content)

        fail_closed = getattr(settings, "CLAMAV_FAIL_CLOSED", not settings.DEBUG)

        if result == "scanner_unavailable":
            message = "Antivirus scanner is unavailable. Please try again later."
            if fail_closed:
                raise ValidationError(message)
            logger.info("Antivirus scanner not available - skipping scan")
            return

        if result.startswith("error:"):
            message = "Antivirus scan failed. Please try again later."
            if fail_closed:
                raise ValidationError(message)
            logger.warning("Antivirus scan error - allowing upload: %s", result)
            return

        if not is_clean:
            raise ValidationError(
                f"File failed antivirus scan: {result}. "
                "Please upload a clean file."
            )
    except ImportError:
        logger.debug("virus_scanner module not available")
    except ValidationError:
        raise
    except Exception as exc:
        if getattr(settings, "CLAMAV_FAIL_CLOSED", not settings.DEBUG):
            raise ValidationError("Antivirus validation failed. Please try again later.") from exc
        logger.error("Antivirus validation error: %s", exc)


def sanitize_pdf_file(file) -> bool:
    """
    Sanitize a PDF file in-place by stripping dangerous embedded content.

    Strips JavaScript, open actions, embedded files, launch actions, and
    additional actions. The file is re-serialized through a clean writer.

    Returns True if sanitization was performed (caller may want to log).
    """
    from django.db.models.fields.files import FieldFile

    if isinstance(file, FieldFile):
        return False

    try:
        from common.pdf_sanitizer import sanitize_pdf
    except ImportError as exc:
        logger.exception("PDF sanitizer module is unavailable")
        raise ValidationError("PDF security scanning is unavailable. Please try again later.") from exc

    try:
        sanitized, warnings = sanitize_pdf(file)
        if sanitized:
            file.file = io.BytesIO(sanitized)
            file.size = len(sanitized)
            file.seek(0)
            if warnings:
                logger.info("PDF sanitized: %s", "; ".join(warnings))
            return True
        if warnings:
            logger.error("PDF sanitizer could not verify the upload: %s", "; ".join(warnings))
            raise ValidationError("PDF could not be safely scanned. Please upload a valid PDF.")
        file.seek(0)
        return False
    except ValidationError:
        raise
    except Exception as exc:
        logger.exception("PDF sanitization error")
        raise ValidationError("PDF could not be safely scanned. Please try again later.") from exc


def validate_document_file(file):
    from django.db.models.fields.files import FieldFile

    if isinstance(file, FieldFile):
        return

    ext = os.path.splitext(file.name)[1].lower()
    allowed_extensions = [".pdf", ".doc", ".docx", ".jpg", ".jpeg", ".png"]

    if ext not in allowed_extensions:
        raise ValidationError(f"Invalid file type. Allowed types: {', '.join(allowed_extensions)}")

    validate_file_size(file, MAX_DOCUMENT_SIZE)

    if ext == ".pdf":
        if file.content_type != "application/pdf":
            raise ValidationError("Invalid PDF MIME type.")

        file.seek(0)
        header = file.read(5)
        file.seek(0)

        if not header.startswith(PDF_MAGIC_BYTES):
            raise ValidationError("File content does not match PDF format. Possible file spoofing attempt.")

        # PDF-specific security: sanitize embedded dangerous content
        if not getattr(settings, "ASYNC_FILE_SCANNING_ENABLED", False):
            sanitize_pdf_file(file)
            validate_antivirus(file)

    if ext in [".jpg", ".jpeg", ".png"]:
        validate_image_file(file)

    # For Word documents, attempt antivirus scan (content-type check already passed)
    if ext in [".doc", ".docx"] and not getattr(settings, "ASYNC_FILE_SCANNING_ENABLED", False):
        validate_antivirus(file)


def validate_document_review_upload(file):
    """
    Validate AI document-review uploads with the same AV/PDF controls as the vault.

    Allows ``.pdf``, ``.doc``, ``.docx``, and ``.txt`` (TXT is review-only).
    """
    from django.db.models.fields.files import FieldFile

    if isinstance(file, FieldFile):
        return

    ext = os.path.splitext(file.name)[1].lower()
    allowed_extensions = [".pdf", ".doc", ".docx", ".txt"]

    if ext not in allowed_extensions:
        raise ValidationError(
            f"Invalid file type. Allowed types: {', '.join(allowed_extensions)}"
        )

    validate_file_size(file, MAX_DOCUMENT_SIZE)

    if ext == ".pdf":
        content_type = (getattr(file, "content_type", None) or "").lower()
        if content_type and content_type not in {"application/pdf", "application/x-pdf"}:
            raise ValidationError("Invalid PDF MIME type.")

        file.seek(0)
        header = file.read(5)
        file.seek(0)
        if not header.startswith(PDF_MAGIC_BYTES):
            raise ValidationError(
                "File content does not match PDF format. Possible file spoofing attempt."
            )

        if not getattr(settings, "ASYNC_FILE_SCANNING_ENABLED", False):
            sanitize_pdf_file(file)
            validate_antivirus(file)
        return

    if ext in {".doc", ".docx"} and not getattr(settings, "ASYNC_FILE_SCANNING_ENABLED", False):
        validate_antivirus(file)
        return

    if ext == ".txt" and not getattr(settings, "ASYNC_FILE_SCANNING_ENABLED", False):
        # Plain text still goes through ClamAV when fail-closed scanning is on.
        validate_antivirus(file)


def validate_cv_file(file):
    ext = os.path.splitext(file.name)[1].lower()

    if ext != ".pdf":
        raise ValidationError("CV must be in PDF format only.")

    validate_file_size(file, MAX_CV_SIZE)

    if file.content_type != "application/pdf":
        raise ValidationError("Invalid PDF MIME type. Please upload a valid PDF.")

    file.seek(0)
    header = file.read(5)
    file.seek(0)

    if not header.startswith(PDF_MAGIC_BYTES):
        raise ValidationError("File content does not match PDF format. File may be corrupted or spoofed.")

    if not getattr(settings, "ASYNC_FILE_SCANNING_ENABLED", False):
        sanitize_pdf_file(file)
        validate_antivirus(file)


def validate_video_file(file):
    ext = os.path.splitext(file.name)[1].lower()
    allowed_extensions = [".mp4", ".mov", ".avi", ".webm"]

    if ext not in allowed_extensions:
        raise ValidationError(f"Invalid video type. Allowed types: {', '.join(allowed_extensions)}")

    validate_file_size(file, MAX_VIDEO_SIZE)

    allowed_mime_types = ["video/mp4", "video/quicktime", "video/x-msvideo", "video/webm"]
    if file.content_type not in allowed_mime_types:
        raise ValidationError("Invalid video MIME type. Please upload a valid video.")


def validate_media_file(file):
    ext = os.path.splitext(file.name)[1].lower()

    if ext in [".jpg", ".jpeg", ".png", ".gif", ".webp"]:
        validate_image_file(file)
    elif ext in [".mp4", ".mov", ".avi", ".webm"]:
        validate_video_file(file)
    else:
        raise ValidationError("Invalid media file. Must be an image or video.")


# Keep validator function serialization stable for historical Django migrations.
# Active code imports these through domain modules; migrations may continue to
# serialize function paths through the retired project-core validator module.
for _validator_func in (
    validate_file_size,
    check_magic_bytes,
    validate_image_file,
    validate_document_file,
    validate_cv_file,
    validate_video_file,
    validate_media_file,
    validate_antivirus,
    sanitize_pdf_file,
):
    _validator_func.__module__ = "common.file_validators"

del _validator_func
