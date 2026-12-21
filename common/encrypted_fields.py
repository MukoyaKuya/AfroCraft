"""
Encrypted model fields for Ujuzi.Space.

Provides a transparent ``EncryptedTextField`` that stores ciphertext in the
database and decrypts on read.  Uses ``cryptography.fernet`` (AES-128-CBC +
HMAC-SHA256) — a well-audited, high-level symmetric encryption primitive.

Configuration
─────────────
Set ``DB_FIELD_ENCRYPTION_KEY`` in your environment to a URL-safe base64-encoded
32-byte key.  Generate one with:

    python -c "
    from cryptography.fernet import Fernet
    print(Fernet.generate_key().decode())
    "

Paste the output into your secret manager / `.env` file.

Key rotation
────────────
Fernet supports multi-key rotation via ``MultiFernet``.  To rotate:

1. Generate a new key.
2. Set ``DB_FIELD_ENCRYPTION_KEY=<new_key>,<old_key>`` (comma-separated).
3. Deploy.  New writes use the first (new) key; old ciphertext is decrypted
   with whichever key matches.
4. Run ``python manage.py rotate_encrypted_fields`` (see management commands)
   to re-encrypt all rows with the new key.
5. Remove the old key from the env var.

Development / test mode
────────────────────────
If ``DB_FIELD_ENCRYPTION_KEY`` is not set, ``EncryptedTextField`` stores
plaintext with a DEBUG-level warning.  This is intentional — tests and local
dev should not require a key.  Never leave the key unset in production.

Searching encrypted fields
──────────────────────────
Encrypted fields **cannot be filtered or ordered** in the ORM — the database
sees only ciphertext.  Only use ``EncryptedTextField`` for data that is never
used in WHERE clauses (e.g. user_agent, device_info, raw PII blobs).
"""

import base64
import logging
import os

from django.db import models

logger = logging.getLogger(__name__)

# ── Key loading ────────────────────────────────────────────────────────────────

def _load_fernet():
    """Load Fernet instance(s) from DB_FIELD_ENCRYPTION_KEY env var.

    Supports comma-separated keys for rotation (first key is used for
    new writes; all keys are tried for decryption).

    Returns None if the env var is not set (dev/test mode).
    """
    raw = os.environ.get("DB_FIELD_ENCRYPTION_KEY", "").strip()
    if not raw:
        return None

    try:
        from cryptography.fernet import Fernet, MultiFernet  # noqa: PLC0415
        keys = [k.strip() for k in raw.split(",") if k.strip()]
        if len(keys) == 1:
            return Fernet(keys[0].encode())
        return MultiFernet([Fernet(k.encode()) for k in keys])
    except Exception as exc:
        logger.error(
            "DB_FIELD_ENCRYPTION_KEY is set but could not initialise Fernet: %s. "
            "Encrypted fields will fall back to plaintext.",
            exc,
        )
        return None


# Module-level singleton — loaded once per process.
# In production this runs at startup; in tests it is set to None (no key).
_fernet = _load_fernet()


# ── EncryptedTextField ─────────────────────────────────────────────────────────

class EncryptedTextField(models.TextField):
    """A TextField that transparently encrypts on save and decrypts on load.

    Database storage: ciphertext is stored as a UTF-8 string prefixed with
    ``enc:`` so that:
    - Old plaintext rows (before encryption was added) are detected and
      returned as-is (graceful migration path).
    - The prefix prevents accidental double-encryption.

    Limitations:
    - **Not searchable** — never use in filter()/exclude()/order_by().
    - **Not indexable** — do not add db_index=True.
    - Increases column size by ~30-40 % (base64 overhead).
    """

    _CIPHER_PREFIX = "enc:"

    def from_db_value(self, value, expression, connection):  # noqa: ARG002
        return self._decrypt(value)

    def to_python(self, value):
        return self._decrypt(value) if isinstance(value, str) else value

    def get_prep_value(self, value):
        if value is None:
            return value
        if not isinstance(value, str):
            value = str(value)
        return self._encrypt(value)

    # ── Internal helpers ───────────────────────────────────────────────────────

    def _encrypt(self, plaintext: str) -> str:
        """Return ``enc:<base64-ciphertext>`` or plaintext if no key is set."""
        if _fernet is None:
            logger.debug(
                "DB_FIELD_ENCRYPTION_KEY not set; storing field value as plaintext. "
                "Set the key before deploying to production."
            )
            return plaintext
        if plaintext.startswith(self._CIPHER_PREFIX):
            # Already encrypted — do not double-encrypt.
            return plaintext
        token = _fernet.encrypt(plaintext.encode("utf-8"))
        return self._CIPHER_PREFIX + base64.urlsafe_b64encode(token).decode("ascii")

    def _decrypt(self, value: str | None) -> str | None:
        """Return decrypted plaintext, or the raw value if decryption fails."""
        if value is None:
            return value
        if not isinstance(value, str):
            return value
        if not value.startswith(self._CIPHER_PREFIX):
            # Plaintext (unencrypted legacy row or dev mode).
            return value
        if _fernet is None:
            logger.warning(
                "EncryptedTextField: DB_FIELD_ENCRYPTION_KEY not set but an encrypted "
                "value was found in the database. Cannot decrypt — returning raw ciphertext."
            )
            return value
        try:
            raw_token = base64.urlsafe_b64decode(value[len(self._CIPHER_PREFIX):].encode("ascii"))
            return _fernet.decrypt(raw_token).decode("utf-8")
        except Exception as exc:
            logger.error("EncryptedTextField decryption failed: %s", exc)
            # Return None rather than corrupt ciphertext.
            return None

    def deconstruct(self):
        """Ensure migrations store this as EncryptedTextField, not TextField."""
        name, path, args, kwargs = super().deconstruct()
        path = "common.encrypted_fields.EncryptedTextField"
        return name, path, args, kwargs
