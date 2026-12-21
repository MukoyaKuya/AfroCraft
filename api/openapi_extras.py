"""
OpenAPI enrichment metadata for the Ujuzi.Space REST API.

Keeps the NinjaAPI instantiation in ``api/urls.py`` clean by externalising
all OpenAPI spec extras here. Attach via:

    from api.openapi_extras import OPENAPI_EXTRA
    api = NinjaAPI(..., openapi_extra=OPENAPI_EXTRA)

References:
    https://django-ninja.dev/guides/openapi-extra/
"""

# ── Standard error envelope schema ─────────────────────────────────────────
# All 4xx / 5xx responses from Ujuzi.Space follow this shape.
# Declaring it here registers it as an OpenAPI component so the Swagger UI
# shows it on every exception-handler response and clients can reference it
# from generated SDKs.

_ERROR_ENVELOPE_SCHEMA = {
    "ErrorEnvelope": {
        "type": "object",
        "required": ["request_id", "error_code", "message", "details"],
        "properties": {
            "request_id": {
                "type": "string",
                "format": "uuid",
                "description": "Unique ID for this request — include in support tickets for trace correlation.",
                "example": "a3f9c1e2-48b7-4d2a-93f6-7b8e2d1a4c5f",
            },
            "error_code": {
                "type": "string",
                "description": "Machine-readable error code (DOMAIN_REASON format).",
                "example": "AUTH_TOKEN_EXPIRED",
            },
            "message": {
                "type": "string",
                "description": "Human-readable error description (English).",
                "example": "Your session has expired. Please log in again.",
            },
            "details": {
                "type": "object",
                "description": "Additional structured context (field errors, conflict info, etc.).",
                "additionalProperties": True,
                "example": {},
            },
        },
    }
}

# ── Common response references ──────────────────────────────────────────────
# Router endpoints can attach these to document standard error responses
# without repeating the schema inline:
#
#   @router.get("/resource/{id}", openapi_extra={"responses": COMMON_ERROR_RESPONSES})
#   def get_resource(request, id: int): ...

COMMON_ERROR_RESPONSES = {
    "401": {
        "description": "Authentication required or token expired.",
        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorEnvelope"}}},
    },
    "403": {
        "description": "Insufficient permissions.",
        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorEnvelope"}}},
    },
    "404": {
        "description": "Resource not found.",
        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorEnvelope"}}},
    },
    "422": {
        "description": "Request validation failed.",
        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorEnvelope"}}},
    },
    "429": {
        "description": "Rate limit exceeded.",
        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorEnvelope"}}},
    },
    "500": {
        "description": "Internal server error.",
        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorEnvelope"}}},
    },
}

# ── Top-level OpenAPI extra block ───────────────────────────────────────────
# Passed directly to NinjaAPI(openapi_extra=...).  Django Ninja deep-merges
# this into the generated spec, so existing auto-generated schemas are kept.

OPENAPI_EXTRA = {
    "info": {
        "contact": {
            "name": "Ujuzi.Space Engineering",
            "email": "engineering@ujuzi.com",
            "url": "https://ujuzi.com/developers",
        },
        "license": {
            "name": "Proprietary",
            "url": "https://ujuzi.com/terms",
        },
        "termsOfService": "https://ujuzi.com/terms",
        "x-logo": {
            "url": "https://ujuzi.com/static/img/logo.png",
            "altText": "Ujuzi.Space Logo",
        },
    },
    "servers": [
        {
            "url": "https://ujuzi.com/api/v1",
            "description": "Production",
        },
        {
            "url": "https://ujuzi-git-1073897174388.europe-north2.run.app/api/v1",
            "description": "Staging (Cloud Run)",
        },
        {
            "url": "http://localhost:8080/api/v1",
            "description": "Local development",
        },
    ],
    "components": {
        "schemas": _ERROR_ENVELOPE_SCHEMA,
        "securitySchemes": {
            "BearerAuth": {
                "type": "http",
                "scheme": "bearer",
                "bearerFormat": "JWT",
                "description": (
                    "Obtain a token pair from `POST /auth/login`. "
                    "Send the `access_token` in the `Authorization: Bearer <token>` header. "
                    "Access tokens expire after 60 minutes; use `POST /auth/refresh` to renew."
                ),
            }
        },
    },
    # Apply BearerAuth globally — individual public endpoints can override with security=[]
    "security": [{"BearerAuth": []}],
    "tags": [
        {"name": "Authentication", "description": "Login, logout, token refresh, and user profile."},
        {"name": "Creators", "description": "Creator directory, profiles, and availability slots."},
        {"name": "Bookings", "description": "Appointment booking and management."},
        {"name": "Jobs", "description": "Legal job postings and proposals."},
        {"name": "Messages", "description": "In-app direct messaging."},
        {"name": "Community", "description": "Q&A forum, questions, and answers."},
        {"name": "AI Assistant", "description": "AI-powered project scoping assistant."},
        {"name": "Notifications", "description": "User notifications and read status."},
        {"name": "Audit", "description": "Security audit log access (staff only)."},
    ],
    "externalDocs": {
        "description": "Full Ujuzi.Space developer documentation",
        "url": "https://ujuzi.com/developers",
    },
}
