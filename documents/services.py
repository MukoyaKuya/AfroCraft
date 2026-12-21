import mimetypes
import uuid

from django.core.cache import cache
from django.http import FileResponse, Http404
from django.utils.text import get_valid_filename

SHARE_TTL_SECONDS = 86400


def get_or_create_share_token(document):
    cache_key = f"doc_share_{document.id}"
    token = cache.get(cache_key)
    created = False

    if not token:
        created = True
        token = uuid.uuid4().hex
        cache.set(cache_key, token, timeout=SHARE_TTL_SECONDS)
        cache.set(f"doc_token_{token}", document.id, timeout=SHARE_TTL_SECONDS)

    if not document.is_shared:
        document.is_shared = True
        document.save(update_fields=["is_shared"])

    return token, created


def get_document_id_for_share_token(token):
    return cache.get(f"doc_token_{token}")


def get_share_token_for_document(document):
    return cache.get(f"doc_share_{document.id}")


def revoke_share_token(document):
    token = cache.get(f"doc_share_{document.id}")
    cache.delete(f"doc_share_{document.id}")
    if token:
        cache.delete(f"doc_token_{token}")


def document_file_response(document, *, attachment=True):
    if not document.file:
        raise Http404("Document file not found.")

    try:
        file_obj = document.file.open("rb")
    except FileNotFoundError as exc:
        raise Http404("Document file not found.") from exc

    filename = get_valid_filename(document.file.name.rsplit("/", 1)[-1] or f"document-{document.pk}")
    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    response = FileResponse(
        file_obj,
        as_attachment=attachment,
        filename=filename,
        content_type=content_type,
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Referrer-Policy"] = "no-referrer"
    return response
