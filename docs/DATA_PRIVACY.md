# Ujuzi.Space Data Privacy

This is an engineering reference for the personal data Ujuzi.Space stores and
the controls implemented in code. The user-facing privacy policy is served at
`/legal/privacy/` (template-driven); keep the two consistent. Kenya's Data
Protection Act and GDPR principles (lawfulness, purpose limitation,
minimisation, storage limitation, integrity) are the reference frame.

---

## Data Inventory

| Data | Where | Purpose |
|------|-------|---------|
| Name, username, email, profile image | `users.User` | Account and identity |
| Creator profile: bio, skills, rates, city, phone, links, portfolio | `profiles.CreatorProfile` | Public directory and matching |
| Verification files (`qualification_certificate`), background-check status/notes | `profiles.CreatorProfile` | Staff verification |
| Agency details | `profiles.Agency`, `AgencyImage` | Public agency listing |
| Appointments, reviews, recommendations | `bookings`, `profiles` | Service delivery and reputation |
| Jobs, proposals, milestones | `jobs` | Hiring workflow |
| Messages, WorkRoom notes, Q&A/SkillHub posts | `messaging`, `workrooms`, `community` | Communication |
| Vault documents and AI summaries | `documents.Document` | User-controlled storage |
| AI review uploads/results | `documents.DocumentReviewRequest` | Temporary; deleted after `DOCUMENT_REVIEW_RETENTION_DAYS` (default 30) |
| AI chat sessions/messages | `ai_assistant` | Project scoping |
| M-Pesa phone numbers, receipts, wallet ledger, payouts | `payments`, `profiles.Sponsorship`, `marketplace.TemplatePurchase` | Financial records |
| Profile views (viewer, IP address) | `profiles.ProfileView` | Creator analytics |
| Audit log (user, action, IP, encrypted user agent), blocked IPs, reports | `security` | Security and abuse handling |

---

## Controls in Code

- **Transport**: HTTPS enforced in production settings (HSTS, secure cookies).
- **Field encryption**: `common.encrypted_fields.EncryptedTextField` (key
  `DB_FIELD_ENCRYPTION_KEY`), used for sensitive text such as
  `AuditLog.user_agent`. See [runbooks/database_encryption.md](runbooks/database_encryption.md).
- **Private media**: creator verification files and report evidence are served
  only through authenticated, object-level-checked views
  (`/media/creators/documents/...`, `/media/reports/...`); the GCS bucket must
  stay private (`GS_PUBLIC_MEDIA=True` is rejected in production).
- **Uploads**: type/size/magic-byte validation, PDF sanitisation, ClamAV scan.
- **Access control**: role and ownership checks in views/selectors; staff
  surfaces require MFA in production.
- **Sharing**: vault share links expire after 24 hours and can be revoked.
- **AI providers**: chat messages and document text are sent to Gemini (or Groq
  as fallback) for processing. Do not add other recipients without updating
  the privacy policy.

---

## Data Subject Requests

There is no self-service account deletion or data export in the application.
Access and rectification are available through profile editing
(`/dashboard/edit-profile/`, `/dashboard/settings/`). Deletion and export
requests are handled by staff through the Django admin; deleting a `User`
cascades to most owned records (profiles, documents, messages, wallet).

Privacy contact details come from settings (`PLATFORM_EMAIL`, `PLATFORM_PHONE`,
`COMPANY_NAME`, `COMPANY_ADDRESS`); do not hard-code contact addresses in docs
or templates.

---

## Related Documentation

- [Document Management](DOCUMENT_MANAGEMENT.md)
- [Security Operations](SECURITY_OPERATIONS.md)
- [OWASP Compliance](OWASP_COMPLIANCE.md)
