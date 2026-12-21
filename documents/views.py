import logging
import os

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST
from django_ratelimit.decorators import ratelimit

from common.file_validators import MAX_DOCUMENT_SIZE, validate_document_review_upload
from documents.forms import (
    VaultDocumentDeleteForm,
    VaultDocumentRenameForm,
    VaultDocumentShareForm,
    VaultDocumentUploadForm,
)
from documents.models import Document, DocumentReviewRequest
from documents.selectors import get_owned_document_or_404, get_shared_document_or_404
from documents.services import (
    SHARE_TTL_SECONDS,
    document_file_response,
    get_document_id_for_share_token,
    get_or_create_share_token,
    get_share_token_for_document,
    revoke_share_token,
)
from documents.tasks import perform_document_review_task
from security.audit_service import AuditService
from security.decorators import sensitive_action_required

logger = logging.getLogger(__name__)

MAX_DOC_REVIEW_SIZE = MAX_DOCUMENT_SIZE
ALLOWED_DOC_REVIEW_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt"}


@login_required
@never_cache
def document_list_view(request):
    """List the current user's uploaded documents with search and category filters."""
    base_documents = request.user.documents.all()
    documents = base_documents.order_by("-upload_date")

    query = request.GET.get("q", "").strip()
    if query:
        documents = documents.filter(title__icontains=query)

    category = request.GET.get("cat", "").strip()
    if category:
        documents = documents.filter(category=category)

    stats = base_documents.aggregate(
        total_documents=Count("id"),
        ai_processed_count=Count("id", filter=Q(is_ai_processed=True)),
        shared_count=Count("id", filter=Q(is_shared=True)),
    )
    filtered_count = documents.count() if query or category else stats["total_documents"]
    category_labels = dict(Document.Category.choices)

    return render(
        request,
        "documents/list.html",
        {
            "documents": documents,
            "search_query": query,
            "current_cat": category,
            "current_cat_label": category_labels.get(category, "All documents"),
            "categories": Document.Category.choices,
            "total_documents": stats["total_documents"],
            "filtered_count": filtered_count,
            "ai_processed_count": stats["ai_processed_count"],
            "shared_count": stats["shared_count"],
        },
    )


@login_required
@never_cache
def document_upload_view(request):
    """Upload a new document to the secure vault."""
    if request.method == "POST":
        form = VaultDocumentUploadForm(request.POST, request.FILES)
        if form.is_valid():
            document = form.save(commit=False)
            document.user = request.user
            document.save()
            AuditService.log_resource_event(
                request=request,
                event_type="document_uploaded",
                resource_type="Document",
                resource_id=document.id,
                details={"category": document.category},
            )

            from documents.tasks import process_vault_document

            process_vault_document.delay(document.id)
            messages.success(request, "Document uploaded successfully. AI is processing it for summaries and tags.")
            return redirect("document_list")
    else:
        form = VaultDocumentUploadForm()

    return render(request, "documents/upload.html", {"form": form})


@login_required
@never_cache
def document_detail_view(request, doc_id):
    """View document metadata and access the download/preview link."""
    document = get_owned_document_or_404(request.user, doc_id)
    AuditService.log_resource_event(
        request=request,
        event_type="document_viewed",
        resource_type="Document",
        resource_id=document.id,
    )

    return render(
        request,
        "documents/detail.html",
        {
            "doc": document,
            "share_token": get_share_token_for_document(document),
        },
    )


@login_required
@require_POST
def document_rename_view(request, doc_id):
    """Rename a document title."""
    document = get_owned_document_or_404(request.user, doc_id)
    form = VaultDocumentRenameForm(request.POST)
    if form.is_valid():
        document.title = form.cleaned_data["title"]
        document.save(update_fields=["title"])
        AuditService.log_resource_event(
            request=request,
            event_type="document_renamed",
            resource_type="Document",
            resource_id=document.id,
        )
        messages.success(request, "Document renamed successfully.")
    else:
        messages.error(request, "Enter a valid document title.")

    return redirect("document_detail", doc_id=document.id)


@login_required
@sensitive_action_required
@require_POST
def document_share_view(request, doc_id):
    """Generate a time-limited share token for an owned document."""
    document = get_owned_document_or_404(request.user, doc_id)
    form = VaultDocumentShareForm(request.POST)
    if not form.is_valid():
        return JsonResponse({"error": "Invalid request."}, status=400)

    token, created = get_or_create_share_token(document)
    if not document.is_shared:
        document.is_shared = True
        document.save(update_fields=["is_shared"])

    AuditService.log_resource_event(
        request=request,
        event_type="document_share_link_created" if created else "document_share_link_reused",
        resource_type="Document",
        resource_id=document.id,
        details={"expires_in_seconds": SHARE_TTL_SECONDS},
        severity="medium",
    )

    share_url = request.build_absolute_uri(f"/secure/vault/shared/{token}/")
    return JsonResponse({"share_url": share_url, "expires_in": "24 hours"})


@login_required
@sensitive_action_required
@require_POST
def document_unshare_view(request, doc_id):
    """Revoke a document's bearer link immediately."""
    document = get_owned_document_or_404(request.user, doc_id)
    revoke_share_token(document)
    if document.is_shared:
        document.is_shared = False
        document.save(update_fields=["is_shared"])

    AuditService.log_resource_event(
        request=request,
        event_type="document_share_link_revoked",
        resource_type="Document",
        resource_id=document.id,
        severity="medium",
    )
    return JsonResponse({"status": "revoked"})


@never_cache
def document_shared_view(request, token):
    """Public endpoint to access a shared document via a time-limited token."""
    doc_id = get_document_id_for_share_token(token)
    if not doc_id:
        return HttpResponse(
            "<h2>This share link has expired or is invalid.</h2>",
            content_type="text/html",
            status=410,
        )

    document = get_shared_document_or_404(doc_id)
    AuditService.log_resource_event(
        request=request,
        event_type="document_shared_link_accessed",
        resource_type="Document",
        resource_id=document.id,
        details={"owner_id": document.user_id},
        severity="medium",
    )
    response = render(request, "documents/shared.html", {"doc": document, "share_token": token})
    response["Referrer-Policy"] = "no-referrer"
    return response


@login_required
@sensitive_action_required
@never_cache
def document_download_view(request, doc_id):
    """Download an owned vault document through an authenticated endpoint."""
    document = get_owned_document_or_404(request.user, doc_id)
    AuditService.log_resource_event(
        request=request,
        event_type="document_downloaded",
        resource_type="Document",
        resource_id=document.id,
    )
    return document_file_response(document)


@never_cache
def document_shared_download_view(request, token):
    """Download a shared document through the same bearer token used for the share page."""
    doc_id = get_document_id_for_share_token(token)
    if not doc_id:
        return HttpResponse(
            "<h2>This share link has expired or is invalid.</h2>",
            content_type="text/html",
            status=410,
        )

    document = get_shared_document_or_404(doc_id)
    AuditService.log_resource_event(
        request=request,
        event_type="document_shared_link_downloaded",
        resource_type="Document",
        resource_id=document.id,
        details={"owner_id": document.user_id},
        severity="medium",
    )
    return document_file_response(document)


@login_required
@sensitive_action_required
@require_POST
def document_delete_view(request, doc_id):
    """Delete an owned vault document."""
    document = get_owned_document_or_404(request.user, doc_id)
    form = VaultDocumentDeleteForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Invalid delete request.")
        return redirect("document_detail", doc_id=document.id)

    AuditService.log_resource_event(
        request=request,
        event_type="document_deleted",
        resource_type="Document",
        resource_id=document.id,
        severity="medium",
    )
    revoke_share_token(document)
    document.delete()
    messages.success(request, "Document deleted.")

    return redirect("document_list")


@login_required
@ratelimit(key="user", rate="20/h", method="POST", block=True)
@require_http_methods(["GET", "POST"])
def document_review_view(request):
    """
    GET renders the AI document-review upload interface.
    POST creates a background review request.
    """
    if request.method == "GET":
        return render(
            request,
            "ai/document_review.html",
            {
                "page_title": "AI Document Review",
                "max_size_mb": MAX_DOC_REVIEW_SIZE // (1024 * 1024),
            },
        )

    uploaded_file = request.FILES.get("document")
    if not uploaded_file:
        return JsonResponse({"error": "No document uploaded."}, status=400)

    file_name = uploaded_file.name.lower()
    extension = "." + file_name.rsplit(".", 1)[-1] if "." in file_name else ""
    if extension not in ALLOWED_DOC_REVIEW_EXTENSIONS:
        return JsonResponse(
            {"error": "Unsupported file type. Please upload PDF, DOCX, DOC or TXT."},
            status=400,
        )

    try:
        from django.core.exceptions import ValidationError

        validate_document_review_upload(uploaded_file)
    except ValidationError as exc:
        message = "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
        return JsonResponse({"error": message}, status=400)

    try:
        review_request = DocumentReviewRequest.objects.create(
            user=request.user,
            uploaded_file=uploaded_file,
        )
        perform_document_review_task.delay(review_request.id)

        return JsonResponse(
            {
                "status": "initiated",
                "request_id": review_request.id,
                "filename": uploaded_file.name,
            }
        )
    except Exception as exc:
        logger.error("[DocReview] Initiation failed: %s", exc, exc_info=True)
        if "review_request" in locals():
            try:
                review_request.uploaded_file.delete(save=False)
                review_request.delete()
            except Exception:
                logger.exception("Failed to clean up unqueued document review %s", review_request.pk)
        return JsonResponse({"error": "Failed to start analysis. Please try again later."}, status=503)


@login_required
@ratelimit(key="user", rate="60/m", block=True)
@require_http_methods(["GET", "POST"])
@never_cache
def document_review_status(request, request_id):
    """Return the status and result for one of the current user's AI document reviews."""
    try:
        review_request = DocumentReviewRequest.objects.get(id=request_id, user=request.user)

        if request.method == "POST":
            from django.db import transaction

            with transaction.atomic():
                review_request = DocumentReviewRequest.objects.select_for_update().get(
                    id=request_id,
                    user=request.user,
                )
                should_retry = review_request.status == DocumentReviewRequest.Status.FAILED
                if should_retry:
                    review_request.status = DocumentReviewRequest.Status.PENDING
                    review_request.error_message = ""
                    review_request.save(update_fields=["status", "error_message", "updated_at"])

            if should_retry:
                try:
                    perform_document_review_task.delay(review_request.id)
                except Exception:
                    logger.exception("Could not queue retry for document review %s", request_id)
                    DocumentReviewRequest.objects.filter(
                        id=request_id,
                        user=request.user,
                        status=DocumentReviewRequest.Status.PENDING,
                    ).update(
                        status=DocumentReviewRequest.Status.FAILED,
                        error_message="Analysis could not be queued. Please try again later.",
                    )
                    return JsonResponse({"error": "Analysis could not be queued. Please try again later."}, status=503)
                return JsonResponse({"id": request_id, "status": DocumentReviewRequest.Status.PENDING}, status=202)

        response_data = {
            "id": review_request.id,
            "status": review_request.status,
            "filename": os.path.basename(review_request.uploaded_file.name),
            "created_at": review_request.created_at,
        }

        if review_request.status == DocumentReviewRequest.Status.COMPLETED:
            response_data["analysis"] = review_request.results
        elif review_request.status == DocumentReviewRequest.Status.FAILED:
            response_data["error"] = "Analysis failed. You can retry it safely."

        return JsonResponse(response_data)

    except DocumentReviewRequest.DoesNotExist:
        return JsonResponse({"error": "Analysis request not found."}, status=404)
