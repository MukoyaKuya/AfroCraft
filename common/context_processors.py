from django.conf import settings


def media_fallback(request):
    """
    Provide fallback URLs for media files and expose the request ID for support
    and log correlation in templates.
    """
    default_avatar = 'https://api.dicebear.com/7.x/initials/svg?seed=User&backgroundColor=0078D4'

    return {
        'USE_MEDIA_FALLBACK': settings.DEBUG,
        'DEFAULT_AVATAR_URL': default_avatar,
        'request_id': getattr(request, "request_id", None),
    }


def platform_identity(request):
    """Expose the configured product identity to shared templates."""
    return {
        "PLATFORM_NAME": settings.PLATFORM_NAME,
        "PLATFORM_TAGLINE": settings.PLATFORM_TAGLINE,
        "PLATFORM_DESCRIPTION": settings.PLATFORM_DESCRIPTION,
        "PLATFORM_EMAIL": settings.PLATFORM_EMAIL,
        "PLATFORM_URL": settings.PLATFORM_URL,
    }
