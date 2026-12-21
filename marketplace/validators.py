"""Validation for downloadable creator marketplace assets."""

import os
import zipfile

from django.core.exceptions import ValidationError

from common.file_validators import MAX_IMAGE_SIZE, MAX_VIDEO_SIZE, validate_antivirus, validate_image_file

MAX_ASSET_SIZE = MAX_VIDEO_SIZE
ALLOWED_ASSET_EXTENSIONS = {".pdf", ".doc", ".docx", ".zip", ".png", ".jpg", ".jpeg", ".mp3", ".wav", ".mp4"}


def validate_creator_asset_file(file):
    """Validate size, extension, signature, and malware status of a downloadable asset."""
    extension = os.path.splitext(file.name)[1].lower()
    if extension not in ALLOWED_ASSET_EXTENSIONS:
        raise ValidationError(
            "Unsupported asset type. Upload PDF, Office documents, ZIP, images, MP3, WAV, or MP4."
        )
    if file.size > MAX_ASSET_SIZE:
        raise ValidationError("Marketplace assets cannot exceed 50 MB.")

    file.seek(0)
    header = file.read(16)
    file.seek(0)

    valid_signature = {
        ".pdf": header.startswith(b"%PDF-"),
        ".doc": header.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"),
        ".docx": header.startswith(b"PK\x03\x04"),
        ".zip": header.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")),
        ".mp3": header.startswith(b"ID3") or (len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xE0) == 0xE0),
        ".wav": header.startswith(b"RIFF") and header[8:12] == b"WAVE",
        ".mp4": len(header) >= 8 and header[4:8] == b"ftyp",
    }

    if extension in {".png", ".jpg", ".jpeg"}:
        if file.size > MAX_IMAGE_SIZE:
            raise ValidationError("Image assets cannot exceed 5 MB.")
        validate_image_file(file)
    elif not valid_signature.get(extension, False):
        raise ValidationError("File content does not match the selected file type.")

    if extension == ".docx":
        try:
            with zipfile.ZipFile(file) as archive:
                names = set(archive.namelist())
        except (OSError, zipfile.BadZipFile) as exc:
            raise ValidationError("The DOCX file is invalid.") from exc
        finally:
            file.seek(0)
        if "[Content_Types].xml" not in names or "word/document.xml" not in names:
            raise ValidationError("The DOCX file is invalid.")

    if extension == ".pdf":
        from common.file_validators import sanitize_pdf_file

        sanitize_pdf_file(file)

    validate_antivirus(file)
    file.seek(0)
