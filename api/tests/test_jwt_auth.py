"""Tests for api.auth — JWT token lifecycle: creation, verification, blacklisting, refresh."""

from django.contrib.auth import get_user_model
from django.test import TestCase

from api.auth import (
    JWTAuth,
    blacklist_token,
    create_access_token,
    create_refresh_token,
    refresh_access_token,
    verify_token,
)

User = get_user_model()


class TestJWTCreation(TestCase):
    """Tests for JWT token creation functions."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="jwttest", email="jwt@example.com",
            password="testpass123", role=User.Role.CLIENT,
        )

    def test_create_access_token_returns_string(self):
        token = create_access_token(self.user)
        self.assertIsInstance(token, str)
        self.assertTrue(len(token) > 20)

    def test_create_refresh_token_returns_string(self):
        token = create_refresh_token(self.user)
        self.assertIsInstance(token, str)
        self.assertTrue(len(token) > 20)

    def test_access_and_refresh_tokens_differ(self):
        access = create_access_token(self.user)
        refresh = create_refresh_token(self.user)
        self.assertNotEqual(access, refresh)

    def test_tokens_for_different_users_differ(self):
        user2 = User.objects.create_user(
            username="jwtother", email="jwtother@example.com",
            password="testpass123", role=User.Role.CLIENT,
        )
        token1 = create_access_token(self.user)
        token2 = create_access_token(user2)
        self.assertNotEqual(token1, token2)


class TestJWTVerification(TestCase):
    """Tests for JWT token verification."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="jwtverify", email="jwtverify@example.com",
            password="testpass123", role=User.Role.CLIENT,
        )

    def test_valid_access_token_verifies(self):
        token = create_access_token(self.user)
        payload = verify_token(token, expected_type="access")
        self.assertIsNotNone(payload)
        self.assertEqual(payload["user_id"], self.user.id)
        self.assertEqual(payload["token_type"], "access")

    def test_valid_refresh_token_verifies(self):
        token = create_refresh_token(self.user)
        payload = verify_token(token, expected_type="refresh")
        self.assertIsNotNone(payload)
        self.assertEqual(payload["token_type"], "refresh")

    def test_wrong_token_type_rejected(self):
        """Access token fails when expected_type is refresh."""
        token = create_access_token(self.user)
        payload = verify_token(token, expected_type="refresh")
        self.assertIsNone(payload)

    def test_invalid_token_rejected(self):
        payload = verify_token("not.a.valid.token.string", expected_type="access")
        self.assertIsNone(payload)

    def test_empty_token_rejected(self):
        payload = verify_token("", expected_type="access")
        self.assertIsNone(payload)


class TestJWTBlacklisting(TestCase):
    """Tests for token blacklisting (logout/revocation)."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="jwtblack", email="jwtblack@example.com",
            password="testpass123", role=User.Role.CLIENT,
        )

    def test_blacklisted_access_token_rejected(self):
        token = create_access_token(self.user)
        # Verify it works before blacklisting
        self.assertIsNotNone(verify_token(token, expected_type="access"))
        # Blacklist it
        self.assertTrue(blacklist_token(token))
        # Now it should be rejected
        self.assertIsNone(verify_token(token, expected_type="access"))

    def test_blacklist_invalid_token_returns_false(self):
        result = blacklist_token("not.a.valid.token")
        self.assertFalse(result)


class TestJWTRefresh(TestCase):
    """Tests for refresh token rotation."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="jwtrefresh", email="jwtref@example.com",
            password="testpass123", role=User.Role.CLIENT,
        )

    def test_valid_refresh_returns_new_access_token(self):
        refresh = create_refresh_token(self.user)
        tokens = refresh_access_token(refresh)
        self.assertIsNotNone(tokens)
        self.assertIsInstance(tokens["access_token"], str)
        self.assertIsInstance(tokens["refresh_token"], str)
        # Old refresh token is now blacklisted (rotated)
        self.assertIsNone(verify_token(refresh, expected_type="refresh"))
        # New refresh token is usable
        self.assertIsNotNone(
            verify_token(tokens["refresh_token"], expected_type="refresh")
        )

    def test_rotated_refresh_can_be_used_once(self):
        refresh = create_refresh_token(self.user)
        first = refresh_access_token(refresh)
        second = refresh_access_token(first["refresh_token"])
        self.assertIsNotNone(second)
        self.assertIsNone(verify_token(first["refresh_token"], expected_type="refresh"))

    def test_invalid_refresh_returns_none(self):
        result = refresh_access_token("bad.refresh.token")
        self.assertIsNone(result)


class TestJWTAuthBackend(TestCase):
    """Tests for JWTAuth HttpBearer backend."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="jwtauthb", email="jwtauthb@example.com",
            password="testpass123", role=User.Role.CLIENT,
        )
        self.backend = JWTAuth()

    def test_valid_token_authenticates_user(self):
        token = create_access_token(self.user)
        from django.test import RequestFactory
        request = RequestFactory().get("/api/test/")
        authenticated = self.backend.authenticate(request, token)
        self.assertEqual(authenticated, self.user)

    def test_invalid_token_returns_none(self):
        from django.test import RequestFactory
        request = RequestFactory().get("/api/test/")
        result = self.backend.authenticate(request, "bad.token")
        self.assertIsNone(result)

    def test_inactive_user_token_rejected(self):
        self.user.is_active = False
        self.user.save()
        token = create_access_token(self.user)
        from django.test import RequestFactory
        request = RequestFactory().get("/api/test/")
        result = self.backend.authenticate(request, token)
        self.assertIsNone(result)
