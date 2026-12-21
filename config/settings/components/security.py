"""Security, CSP, and rate limiting settings for Ujuzi.Space."""

import os

from config.settings.base import DEBUG

# ==========================================
# SECURITY CONFIGURATION
# ==========================================

# Content Security Policy (CSP)
CSP_DEFAULT_SRC = ("'self'",)
CSP_INCLUDE_NONCE_IN = ['script-src']

# Production allows only self + Jitsi video for scripts.
_PRODUCTION_SCRIPT_SOURCES = (
    "'self'",
    "https://meet.jit.si",
    "https://8x8.vc",
)
# Development adds CDN sources to support hot-reload / local tooling.
_DEVELOPMENT_SCRIPT_SOURCES = _PRODUCTION_SCRIPT_SOURCES + (
    "https://code.jquery.com",
    "https://cdn.jsdelivr.net",
    "https://unpkg.com",
)
CSP_SCRIPT_SRC = _DEVELOPMENT_SCRIPT_SOURCES if DEBUG else _PRODUCTION_SCRIPT_SOURCES

# Styles: self-hosted Tailwind + local fonts — no CDN needed in production.
# 'unsafe-inline' is required for Django template inline <style> blocks
# (accordion animations, keyframes, mobile nav, etc.) across dozens of templates.
# Nonce-based inline styles are impractical when styles are static and
# CSS injection is a low-risk vector compared to script injection.
_PRODUCTION_STYLE_SOURCES = ("'self'", "'unsafe-inline'")
_DEVELOPMENT_STYLE_SOURCES = _PRODUCTION_STYLE_SOURCES + (
    "https://fonts.googleapis.com",
    "https://cdn.jsdelivr.net",
    "https://cdnjs.cloudflare.com",
    "https://unpkg.com",
)
CSP_STYLE_SRC = _DEVELOPMENT_STYLE_SOURCES if DEBUG else _PRODUCTION_STYLE_SOURCES

# Fonts: fully self-hosted in production.
_PRODUCTION_FONT_SOURCES = ("'self'",)
_DEVELOPMENT_FONT_SOURCES = _PRODUCTION_FONT_SOURCES + (
    "https://fonts.googleapis.com",
    "https://fonts.gstatic.com",
    "https://cdnjs.cloudflare.com",
)
CSP_FONT_SRC = _DEVELOPMENT_FONT_SOURCES if DEBUG else _PRODUCTION_FONT_SOURCES

# Images: self, data: URIs, M-Pesa callbacks, Dicebear avatars, GCS media.
CSP_IMG_SRC = (
    "'self'",
    "data:",
    "https://*.safaricom.co.ke",
    "https://api.dicebear.com",
    "https://storage.googleapis.com",
)
# Frames: Jitsi video calls.
CSP_FRAME_SRC = ("'self'", "https://meet.jit.si", "https://8x8.vc")
# Plugins: block Flash, Silverlight, etc.
CSP_OBJECT_SRC = ("'none'",)
# Form submissions: same origin only.
CSP_FORM_ACTION = ("'self'",)
# Base URI: anchor <base> limited to same origin.
CSP_BASE_URI = ("'self'",)

# Connect sources: WebSockets + API calls.
_DEVELOPMENT_CONNECT_SOURCES = ("'self'", "ws://localhost:8000", "ws://127.0.0.1:8000")
_PRODUCTION_CONNECT_SOURCES = ("'self'",)
CSP_CONNECT_SRC = _DEVELOPMENT_CONNECT_SOURCES if DEBUG else _PRODUCTION_CONNECT_SOURCES
# Media (video/audio): can come from Jitsi
CSP_MEDIA_SRC = ("'self'", "https://meet.jit.si", "https://8x8.vc")
# PWA & Service Workers
CSP_MANIFEST_SRC = ("'self'",)
CSP_WORKER_SRC = ("'self'",)

# Production Security Headers (HSTS & Cookies)
# SSL Redirect: Set to True in production, False for local testing with DEBUG=False
# SECURITY FIX: Enable SSL redirect in production (not DEBUG mode)
SECURE_SSL_REDIRECT = not DEBUG  # True in production, False in development

# Cloud Run terminates SSL at the load balancer, so we need to trust the X-Forwarded-Proto header
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Only trust X-Forwarded-For when the immediate peer is a known reverse proxy.
# In development, loopback is trusted so local proxy tooling still works.
#
# Production default is intentionally narrow (loopback + Docker bridge range).
# Override with TRUSTED_PROXY_IPS (comma-separated IPs/CIDRs) for your edge,
# e.g. TRUSTED_PROXY_IPS=172.16.0.0/12,127.0.0.1,::1
_TRUSTED_PROXY_LOOPBACK = ("127.0.0.1", "::1")
_TRUSTED_PROXY_DOCKER_BRIDGE = ("172.16.0.0/12",)


def _parse_trusted_proxy_ips() -> tuple[str, ...]:
    raw = os.getenv("TRUSTED_PROXY_IPS", "").strip()
    if raw:
        return tuple(part.strip() for part in raw.split(",") if part.strip())
    if DEBUG:
        return _TRUSTED_PROXY_LOOPBACK
    # Do NOT trust all RFC1918 by default — that lets any LAN peer spoof XFF.
    return _TRUSTED_PROXY_LOOPBACK + _TRUSTED_PROXY_DOCKER_BRIDGE


TRUSTED_PROXY_IPS = _parse_trusted_proxy_ips()

# Force secure cookies in production for session hijacking prevention
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True

    # HTTP Strict Transport Security (HSTS)
    SECURE_HSTS_SECONDS = 31536000  # 1 year
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
else:
    # Local "Production" Testing (No SSL)
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False
    SECURE_HSTS_SECONDS = 0 # Disable HSTS
    SECURE_HSTS_PRELOAD = False

# Additional Security Headers
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_BROWSER_XSS_FILTER = True
X_FRAME_OPTIONS = 'DENY'
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'


# ==========================================
# BOT & SPAM PREVENTION
# ==========================================

# Rate Limiting
RATELIMIT_ENABLE = not DEBUG  # Disable in development, enable in production
RATELIMIT_USE_CACHE = 'default'
RATELIMIT_VIEW = 'sitewide.views.errors.ratelimit_error_view'  # Custom error page
CSRF_FAILURE_VIEW = 'sitewide.views.errors.csrf_failure'

# Global burst throttle / temporary IP auto-block (see security.middleware.AbuseThrottleMiddleware)
ABUSE_THROTTLE_ENABLED = not DEBUG
ABUSE_WINDOW_SECONDS = 10
ABUSE_SOFT_LIMIT = 60   # requests / window → HTTP 429
ABUSE_HARD_LIMIT = 120  # requests / window → temp BlockedIP + 429
ABUSE_BLOCK_MINUTES = 15
ABUSE_EXEMPT_PREFIXES = (
    "/static/",
    "/media/",
    "/favicon.ico",
    "/webhooks/",
    "/health",
    "/flower/",
)

# Public WebSocket connection caps (per IP, cache-backed)
WS_CONNECTION_CAP_ENABLED = not DEBUG
WS_MAX_CONNECTIONS_PER_IP = 20
WS_CONNECTION_TTL_SECONDS = 3600

# When Cloudflare (or another CDN) terminates TLS in front of Caddy, set
# BEHIND_CLOUDFLARE=True so CF-Connecting-IP is trusted via get_client_ip
# after the reverse-proxy hop (see common.client_ip + docs/EDGE_DDOS.md).
BEHIND_CLOUDFLARE = os.getenv("BEHIND_CLOUDFLARE", "False").lower() in ("1", "true", "yes")

# Spam Detection
SPAM_DETECTION_ENABLED = True
SPAM_SCORE_THRESHOLD = 60  # 0-100 score, 60+ is spam
CHECK_DISPOSABLE_EMAILS = True

# Trust System Settings
TRUST_LEVEL_THRESHOLDS = {
    0: 0,      # New user
    1: 25,     # Verified email
    2: 50,     # Active user
    3: 80,     # Trusted user
}

# Daily Post Limits by Trust Level
DAILY_POST_LIMITS = {
    0: 0,      # New users must verify email first
    1: 5,      # Verified: 5 posts/day
    2: 20,     # Active: 20 posts/day
    3: 100,    # Trusted: 100 posts/day
}

# Content Hash Retention (for duplicate detection)
CONTENT_HASH_RETENTION_HOURS = 24  # How long to keep content hashes

# Honeypot Field Name (should be invisible/hidden in forms)
HONEYPOT_FIELD_NAME = 'website'  # Common bot field

# ── CDN domain CSP allowlist ──────────────────────────────────────────────────
# When CDN_DOMAIN is set in production, allow the CDN origin in relevant
# CSP directives so that static assets served from the CDN are not blocked.
_CDN_DOMAIN = os.getenv('CDN_DOMAIN', '').rstrip('/')
if _CDN_DOMAIN and not DEBUG:
    CSP_SCRIPT_SRC = CSP_SCRIPT_SRC + (_CDN_DOMAIN,)
    CSP_STYLE_SRC = CSP_STYLE_SRC + (_CDN_DOMAIN,)
    CSP_FONT_SRC = CSP_FONT_SRC + (_CDN_DOMAIN,)
    CSP_IMG_SRC = CSP_IMG_SRC + (_CDN_DOMAIN,)
