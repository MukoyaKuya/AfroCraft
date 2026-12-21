# Ujuzi.Space Document Management

The `documents` app provides a personal document vault and an AI review tool
for creative contracts and project briefs. Both are web (session-auth) features;
there are no document endpoints in the REST API.

---

## Document Vault

Model: `documents.Document` (owner `user`, `title`, `file`, `category`,
`description`, `is_shared`, `upload_date`, `ai_summary`, `ai_metadata`,
`is_ai_processed`). Files are stored under `secure_vault/%Y/%m/`.

Categories (`Document.Category`):

| Value | Label |
|---|---|
| `CONTRACT` | Contract / Agreement |
| `BRIEF` | Project Brief / Proposal |
| `ID_PROOF` | Identity Proof |
| `DELIVERABLE` | Deliverable / Asset |
| `INVOICE` | Invoice / Receipt |
| `OTHER` | Other |

Legacy legal categories (`COURT_ORDER`, `EVIDENCE`) were mapped to `OTHER` by
`documents/migrations/0003_map_legacy_categories.py`.

### Routes

| Route | Purpose |
|---|---|
| `/secure/vault/` | List own documents |
| `/secure/vault/upload/` | Upload |
| `/secure/vault/<id>/` | Detail |
| `/secure/vault/<id>/download/` | Download |
| `/secure/vault/<id>/rename/` | Rename |
| `/secure/vault/<id>/share/`, `.../share/revoke/` | Create / revoke a share link |
| `/secure/vault/shared/<token>/` (+ `download/`) | Public view of a shared document |
| `/secure/vault/<id>/delete/` | Delete |

### Upload flow

1. `VaultDocumentUploadForm` validates the file with
   `common.file_validators.validate_document_file`: extensions `.pdf`, `.doc`,
   `.docx`, `.jpg`, `.jpeg`, `.png`; max 10 MB; PDF MIME type and magic bytes;
   PDF sanitization (`common.pdf_sanitizer`); ClamAV scan
   (`common.virus_scanner`, fail-closed in production unless
   `CLAMAV_FAIL_CLOSED=False`).
2. The document is saved and the Celery task
   `documents.tasks.process_vault_document` asks the AI service to extract a
   short summary, key dates, parties and a detected category into
   `ai_summary` / `ai_metadata`.

### Sharing

`documents.services.get_or_create_share_token` stores a random token in the
cache for 24 hours (`SHARE_TTL_SECONDS = 86400`) and marks the document
`is_shared`. Revoking deletes the token. Because tokens live in the cache, a
cache flush also invalidates share links.

---

## AI Contract / Brief Review

Model: `documents.DocumentReviewRequest` (`user`, `uploaded_file` under
`temp_reviews/%Y/%m/%d/`, `status` PENDING/PROCESSING/COMPLETED/FAILED,
`results` JSON, `error_message`).

| Route | Purpose |
|---|---|
| `GET /ai/document-review/` | Upload page |
| `POST /ai/document-review/` | Start a review; returns `{"status": "initiated", "request_id", "filename"}` |
| `/ai/document-review/status/<request_id>/` | Poll status/results (own requests only) |

Flow:

1. Upload is validated by `validate_document_review_upload` (`.pdf`, `.doc`,
   `.docx`, `.txt`; 10 MB; same AV/PDF controls as the vault).
2. `documents.tasks.perform_document_review_task` extracts text (first 15,000
   characters) and sends it with `ai_assistant.services.DOCUMENT_REVIEW_PROMPT`
   to the AI provider. Rate-limit errors are retried with backoff.
3. The review is written from the creator's point of view and returns
   `overall_risk`, `document_type`, `summary`, `parties`, `key_dates`,
   `risk_clauses` (unclear scope, unlimited revisions, payment terms, IP/usage
   rights), `missing_clauses`, `recommendations`, and a `disclaimer` that it is
   automated guidance, not professional advice.
4. `documents.tasks.cleanup_expired_document_reviews` deletes uploads and
   results after `DOCUMENT_REVIEW_RETENTION_DAYS` (default 30).

---

## Storage

Media uses the default storage backend: local `MEDIA_ROOT` in development, or
Google Cloud Storage when `GS_BUCKET_NAME` is set and `DEBUG` is off (private
ACL; `GS_QUERYSTRING_AUTH` controls signed URLs; `GS_PUBLIC_MEDIA=True` is
rejected in production because the bucket also holds private documents).
Creator verification files (`qualification_certificate`) are served only
through the authenticated `/media/creators/documents/<path>` view: staff can
access any file, creators only their own. It checks both the current
`creators/documents/` prefix and the legacy `lawyers/documents/` prefix
(`profiles.models.CREATOR_DOCUMENT_PREFIXES`).

Django upload limits: `DATA_UPLOAD_MAX_MEMORY_SIZE` and
`FILE_UPLOAD_MAX_MEMORY_SIZE` are 10 MB (`config/settings/base.py`).

---

## Related Documentation

- [Feature Catalog](FEATURE_CATALOG.md)
- [Data Privacy](DATA_PRIVACY.md)
- [Configuration Reference](CONFIGURATION_REFERENCE.md)
