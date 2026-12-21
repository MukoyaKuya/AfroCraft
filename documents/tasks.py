"""
Celery tasks for the documents app.

Extracted from core/tasks.py during domain decomposition.
"""

import json
import logging
import os
import tempfile
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)


# ==========================================
# VAULT DOCUMENT AI PROCESSING
# ==========================================

@shared_task(bind=True, max_retries=2)
def process_vault_document(self, document_id):
    """
    Use Gemini AI to analyze a document in the vault.
    Extracts summary, dates, and parties into JSON metadata.
    """
    from ai_assistant.services import AIService
    from documents.models import Document

    try:
        doc = Document.objects.get(id=document_id)
        if not doc.file:
            return "No file found"

        ai = AIService()
        if not ai.model:
            return "AI Service not configured"

        # Determine MIME type
        ext = os.path.splitext(doc.file.name)[1].lower()
        mime_type = "application/pdf"
        if ext in ['.jpg', '.jpeg', '.png']:
            mime_type = f"image/{ext[1:]}"
        elif ext in ['.doc', '.docx']:
            mime_type = "text/plain"

        prompt = (
            "Analyze this project document (contract, brief, invoice, etc.) and provide the following in JSON format:\n"
            "1. 'summary': A 2-sentence executive summary.\n"
            "2. 'dates': A list of key dates found (signing, expiry, etc.).\n"
            "3. 'parties': A list of primary individuals or entities involved.\n"
            "4. 'category': The most accurate category from: Contract, Project Brief, ID Proof, Deliverable, Invoice, Other.\n"
            "Return ONLY a JSON object."
        )

        try:
            if ext in ['.pdf', '.jpg', '.jpeg', '.png']:
                tmp_path = None
                try:
                    with doc.file.open('rb') as source, tempfile.NamedTemporaryFile(delete=False, suffix=ext or '.bin') as tmp:
                        tmp_path = tmp.name
                        for chunk in source.chunks():
                            tmp.write(chunk)
                    result_raw = ai.generate_content_from_file(tmp_path, mime_type, prompt)
                finally:
                    if tmp_path and os.path.exists(tmp_path):
                        os.unlink(tmp_path)
            else:
                result_raw = ai.generate_content_from_text(f"{prompt}\n\nDocument Title: {doc.title}\nDescription: {doc.description}")

            from ai_assistant.services import _clean_json_fence
            result_json = json.loads(_clean_json_fence(result_raw))

            doc.ai_summary = result_json.get('summary', '')
            doc.ai_metadata = {
                'dates': result_json.get('dates', []),
                'parties': result_json.get('parties', []),
                'detected_category': result_json.get('category', '')
            }
            doc.is_ai_processed = True
            doc.save()

            logger.info(f"[Vault AI] Successfully processed document {document_id}")
            return "Success"

        except Exception as e:
            logger.error(f"[Vault AI] Processing failed for doc {document_id}: {e}")
            return str(e)

    except Document.DoesNotExist:
        return "Document not found"
    except Exception as e:
        logger.error(f"[Vault AI] Task error: {e}")
        raise self.retry(exc=e) from e


# ==========================================
# AI DOCUMENT REVIEW
# ==========================================

@shared_task(bind=True, max_retries=10, default_retry_delay=30)
def perform_document_review_task(self, request_id):
    """
    Background task to perform AI document review.
    Retries on rate limits with backoff.
    """
    from ai_assistant.services import (
        DOCUMENT_REVIEW_PROMPT,
        AIRateLimitError,
        AIService,
        _clean_json_fence,
        _extract_text,
    )
    from documents.models import DocumentReviewRequest

    try:
        req = DocumentReviewRequest.objects.get(id=request_id)
        req.status = DocumentReviewRequest.Status.PROCESSING
        req.save()

        ai = AIService()

        # 1. Extract text
        with req.uploaded_file.open('rb') as f:
            document_text = _extract_text(f)

        if not document_text:
            req.status = DocumentReviewRequest.Status.FAILED
            req.error_message = "Could not extract text from the document."
            req.save()
            return "Extraction failed"

        # 2. AI Analysis
        prompt = DOCUMENT_REVIEW_PROMPT.replace("{document_text}", document_text[:15_000])

        try:
            raw_response = ai.generate_content_from_text(prompt)
            results = json.loads(_clean_json_fence(raw_response))

            req.results = results
            req.status = DocumentReviewRequest.Status.COMPLETED
            req.save()
            return "Success"

        except AIRateLimitError as exc:
            logger.warning(f"[DocReviewTask] Rate limit hit for {request_id}, retrying...")
            raise self.retry(exc=exc, countdown=30 * (self.request.retries + 1)) from exc
        except Exception as e:
            logger.error(f"[DocReviewTask] AI error: {e}")
            req.status = DocumentReviewRequest.Status.FAILED
            req.error_message = "AI analysis failed. Please retry later or contact support."
            req.save()
            return "AI failed"

    except DocumentReviewRequest.DoesNotExist:
        return "Request not found"
    except Exception as e:
        logger.error(f"[DocReviewTask] Critical error: {e}")
        raise self.retry(exc=e) from e


@shared_task
def cleanup_expired_document_reviews():
    """Delete temporary AI review uploads and results after the retention period."""
    from documents.models import DocumentReviewRequest

    retention_days = max(int(getattr(settings, "DOCUMENT_REVIEW_RETENTION_DAYS", 30)), 1)
    cutoff = timezone.now() - timedelta(days=retention_days)
    expired_reviews = DocumentReviewRequest.objects.filter(
        updated_at__lt=cutoff,
    ).only("pk", "uploaded_file")

    deleted_count = 0
    for review in expired_reviews.iterator(chunk_size=100):
        try:
            if review.uploaded_file:
                review.uploaded_file.delete(save=False)
            review.delete()
            deleted_count += 1
        except Exception:
            logger.exception("Expired document review cleanup failed for review_id=%s", review.pk)

    return f"Deleted {deleted_count} expired document reviews."
