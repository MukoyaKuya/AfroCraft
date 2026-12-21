from django.test import RequestFactory, TestCase, override_settings

from accounts.socialauth import UjuziGoogleOAuth2Adapter


class GoogleOAuthCallbackUrlTests(TestCase):
    def setUp(self):
        self.request = RequestFactory().get(
            "/accounts/google/login/",
            HTTP_HOST="127.0.0.1:8004",
        )

    @override_settings(
        GOOGLE_OAUTH_CALLBACK_URL="http://127.0.0.1:8004/accounts/google/login/callback/",
        SOCIALACCOUNT_CALLBACK_BASE_URL="",
    )
    def test_explicit_google_callback_url_wins(self):
        adapter = UjuziGoogleOAuth2Adapter(self.request)

        callback_url = adapter.get_callback_url(self.request, app=None)

        self.assertEqual(
            callback_url,
            "http://127.0.0.1:8004/accounts/google/login/callback/",
        )

    @override_settings(
        GOOGLE_OAUTH_CALLBACK_URL="",
        SOCIALACCOUNT_CALLBACK_BASE_URL="https://ujuzi.example",
    )
    def test_callback_base_url_builds_google_callback_path(self):
        adapter = UjuziGoogleOAuth2Adapter(self.request)

        callback_url = adapter.get_callback_url(self.request, app=None)

        self.assertEqual(
            callback_url,
            "https://ujuzi.example/accounts/google/login/callback/",
        )
