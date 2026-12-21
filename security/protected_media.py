"""Authenticated media serving with deny-by-default object-level ACLs."""

from __future__ import annotations

from pathlib import PurePosixPath

from django.contrib.auth.decorators import login_required
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404

from profiles.models import CREATOR_DOCUMENT_PREFIXES, CreatorProfile
from security.models import UserReport


def _safe_relative_path(path: str) -> str:
    """Normalize and reject empty, absolute, or traversal paths."""
    if not path or path.startswith(("/", "\\")):
        raise Http404("Not found")

    normalized = PurePosixPath(path.replace("\\", "/"))
    if normalized.is_absolute() or ".." in normalized.parts or normalized.parts == ():
        raise Http404("Not found")

    return normalized.as_posix()


def _resolve_creator_document(*, user, relative_path: str) -> str | None:
    """Return the storage name of a creator KYC document the user may access.

    Staff may access any creator document; owners only their own files. Files
    uploaded before the creator rename still live under the legacy storage
    prefix, so both prefixes are checked.
    """
    for prefix in CREATOR_DOCUMENT_PREFIXES:
        media_name = f"{prefix}{relative_path}"
        if getattr(user, "is_staff", False):
            if default_storage.exists(media_name):
                return media_name
            continue
        if CreatorProfile.objects.filter(user=user, qualification_certificate=media_name).exists():
            return media_name
    return None


def _can_access_report_evidence(*, user, relative_path: str) -> bool:
    """Staff or the submitting reporter may access report evidence."""
    if getattr(user, "is_staff", False):
        return True

    media_name = f"reports/{relative_path}"
    return UserReport.objects.filter(
        reporter=user,
        evidence_file=media_name,
    ).exists()


@login_required
def protected_creators_media_view(request, path):
    """Serve creator KYC documents with object-level permission checks.

    Access is granted only if:
    - User is staff, or
    - The path matches a KYC file on the requesting user's CreatorProfile

    Unknown or unmatched paths are denied (404), including for the owner.
    """
    relative_path = _safe_relative_path(path)
    media_name = _resolve_creator_document(user=request.user, relative_path=relative_path)
    if media_name is None:
        raise Http404("Document not found")

    return _serve_protected_file(media_name)


@login_required
def protected_reports_media_view(request, path):
    """Serve user-report evidence with object-level permission checks.

    Access is granted only if:
    - User is staff, or
    - User submitted the report that owns the evidence file
    """
    relative_path = _safe_relative_path(path)
    if not _can_access_report_evidence(user=request.user, relative_path=relative_path):
        raise Http404("Document not found")

    return _serve_protected_file(f"reports/{relative_path}")


def _serve_protected_file(storage_name: str):
    """Stream an ACL-approved object through the configured media backend."""
    try:
        stream = default_storage.open(storage_name, "rb")
    except (FileNotFoundError, OSError, ValueError) as exc:
        raise Http404("Document not found") from exc
    response = FileResponse(stream, as_attachment=True)
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response
