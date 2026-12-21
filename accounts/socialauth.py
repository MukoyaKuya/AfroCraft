from allauth.socialaccount.providers.google.views import (
    GoogleOAuth2Adapter,
    login_by_token,
)
from allauth.socialaccount.providers.oauth2.views import (
    OAuth2CallbackView,
    OAuth2LoginView,
)
from django.conf import settings
from django.urls import reverse


class UjuziGoogleOAuth2Adapter(GoogleOAuth2Adapter):
    def get_callback_url(self, request, app):
        callback_url = getattr(settings, "GOOGLE_OAUTH_CALLBACK_URL", "").strip()
        if callback_url:
            return callback_url

        callback_base_url = getattr(settings, "SOCIALACCOUNT_CALLBACK_BASE_URL", "").strip()
        if callback_base_url:
            return f"{callback_base_url.rstrip('/')}{reverse('google_callback')}"

        return super().get_callback_url(request, app)


google_oauth2_login = OAuth2LoginView.adapter_view(UjuziGoogleOAuth2Adapter)
google_oauth2_callback = OAuth2CallbackView.adapter_view(UjuziGoogleOAuth2Adapter)

__all__ = [
    "UjuziGoogleOAuth2Adapter",
    "google_oauth2_callback",
    "google_oauth2_login",
    "login_by_token",
]
