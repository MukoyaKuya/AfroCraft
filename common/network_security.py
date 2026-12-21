"""
Outbound network security — URL allowlist validation for SSRF protection.

Every outbound HTTP request made by the platform should be validated against
the allowlist to prevent Server-Side Request Forgery (SSRF) attacks.

Usage::

    from common.network_security import validate_outbound_url

    url = "https://api.safaricom.co.ke/oauth/v1/generate"
    validate_outbound_url(url)  # raises ValueError if not allowed
"""

import logging
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

# ── Allowlist ──────────────────────────────────────────────────────────────
#
# Only hosts listed here may be contacted by the platform's outbound HTTP
# requests.  Add new integrations here after security review.
#
# The format is ``(hostname, port | None)`` — ``None`` means any port is
# allowed on that host (standard HTTPS/HTTP ports only).

ALLOWED_OUTBOUND_HOSTS: set[tuple[str, int | None]] = {
    # ── M-Pesa (Safaricom Daraja) ──────────────────────────────────────
    ("api.safaricom.co.ke", None),           # Production
    ("sandbox.safaricom.co.ke", None),       # Sandbox


    # ── Africa's Talking SMS ───────────────────────────────────────────
    ("api.africastalking.com", None),        # Production
    ("api.sandbox.africastalking.com", None),# Sandbox

    # ── AI Providers (SDK-based, hardcoded endpoints) ──────────────────
    ("generativelanguage.googleapis.com", None),  # Google Gemini
    ("api.groq.com", None),                       # Groq
}


def validate_outbound_url(url: str, *, label: str = "outbound request") -> str:
    """Validate *url* against the outbound host allowlist.

    Parameters
    ----------
    url
        The full URL to validate (e.g. ``"https://api.example.com/path"``).
    label
        Human-readable label for error messages (e.g. ``"M-Pesa API"``).

    Returns
    -------
    str
        The validated URL (unchanged).

    Raises
    ------
    ValueError
        If the host is not in the allowlist, if the URL is malformed, or if
        a non-HTTPS scheme is used for external calls.

    Example
    -------
    >>> validate_outbound_url("https://api.safaricom.co.ke/oauth/v1/generate")
    'https://api.safaricom.co.ke/oauth/v1/generate'

    >>> validate_outbound_url("http://evil.com/payload")
    ValueError: SSRF blocked: outbound request to 'evil.com' is not allowed.
    """
    try:
        parsed = urlparse(url)
    except Exception as exc:
        raise ValueError(f"SSRF blocked: {label} — malformed URL: {exc}") from exc

    host = parsed.hostname
    if not host:
        raise ValueError(f"SSRF blocked: {label} — no hostname in URL")

    # Require HTTPS for external calls (except localhost / dev-only)
    if parsed.scheme and parsed.scheme.lower() != "https" and host not in ("localhost", "127.0.0.1", "[::1]"):
        raise ValueError(
            f"SSRF blocked: {label} — non-HTTPS scheme '{parsed.scheme}' "
            f"not allowed for host '{host}'"
        )

    port = parsed.port
    allowed = False
    for allowed_host, allowed_port in ALLOWED_OUTBOUND_HOSTS:
        if (host == allowed_host or host.endswith("." + allowed_host)) and (
            allowed_port is None or port == allowed_port
        ):
            allowed = True
            break

    if not allowed:
        raise ValueError(
            f"SSRF blocked: {label} to '{host}' is not in the outbound "
            f"allowlist.  To add this host, update "
            f"``common.network_security.ALLOWED_OUTBOUND_HOSTS``."
        )

    return url



