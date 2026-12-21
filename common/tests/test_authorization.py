"""
Tests for common.authorization — role-based and object-ownership decorators.
"""
from unittest.mock import MagicMock

from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.test import RequestFactory, TestCase

from common.authorization import check_object_permission, require_role

User = get_user_model()


class TestRequireRoleDecorator(TestCase):
    """Tests for the require_role view decorator."""

    def setUp(self):
        self.factory = RequestFactory()
        self.client_user = User.objects.create_user(
            username="roleclient", email="rc@example.com",
            password="testpass123", role=User.Role.CLIENT,
        )
        self.creator_user = User.objects.create_user(
            username="roleadv", email="ra@example.com",
            password="testpass123", role=User.Role.CREATOR,
        )

    def _make_request(self, user):
        """Build a GET request with message storage attached.

        ``require_role`` calls ``messages.error()`` on denial, which requires
        a ``_messages`` attribute on the request. The bare ``RequestFactory``
        does not provide one, so we attach ``FallbackStorage`` here.
        """
        from django.contrib.messages.storage.fallback import FallbackStorage
        request = self.factory.get("/test/")
        request.user = user
        request.session = {}
        request._messages = FallbackStorage(request)
        return request

    def _dummy_view(self, request):
        return HttpResponse("OK")

    def test_allows_correct_role(self):
        """View is accessible when user has the required role."""
        decorated = require_role([User.Role.CLIENT])(self._dummy_view)
        response = decorated(self._make_request(self.client_user))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "OK")

    def test_blocks_wrong_role(self):
        """View is blocked when user has a different role."""
        decorated = require_role([User.Role.CLIENT])(self._dummy_view)
        response = decorated(self._make_request(self.creator_user))
        # Should be a 403 (Forbidden)
        self.assertIn(response.status_code, [302, 403])

    def test_blocks_unauthenticated(self):
        """View redirects when user is not authenticated."""
        decorated = require_role([User.Role.CLIENT])(self._dummy_view)
        mock_user = MagicMock(is_authenticated=False)
        response = decorated(self._make_request(mock_user))
        self.assertEqual(response.status_code, 302)

    def test_allows_multiple_roles(self):
        """View accepts any of the allowed roles."""
        decorated = require_role([User.Role.CLIENT, User.Role.CREATOR])(self._dummy_view)
        request = self.factory.get("/test/")
        request.user = self.creator_user
        response = decorated(request)
        self.assertEqual(response.status_code, 200)


class TestCheckObjectPermission(TestCase):
    """Tests for check_object_permission helper."""

    def setUp(self):
        self.client_user = User.objects.create_user(
            username="permclient", email="pc@example.com",
            password="testpass123", role=User.Role.CLIENT,
        )
        self.admin_user = User.objects.create_superuser(
            username="permadmin", email="pa@example.com",
            password="testpass123",
        )

    def test_unauthenticated_returns_false(self):
        """Returns False for unauthenticated users."""
        unauthenticated = MagicMock(is_authenticated=False)
        obj = MagicMock(user=self.client_user)
        self.assertFalse(check_object_permission(unauthenticated, obj))

    def test_superuser_always_returns_true(self):
        """Superusers bypass ownership checks."""
        obj = MagicMock(user=self.client_user)
        self.assertTrue(check_object_permission(self.admin_user, obj))

    def test_owner_returns_true(self):
        """Object owner has permission."""
        obj = MagicMock(user=self.client_user)
        self.assertTrue(check_object_permission(self.client_user, obj))

    def test_non_owner_returns_false(self):
        """Non-owner without superuser status is denied."""
        other = User.objects.create_user(
            username="other", email="other@example.com",
            password="testpass123", role=User.Role.CLIENT,
        )
        obj = MagicMock(user=self.client_user)
        self.assertFalse(check_object_permission(other, obj))

    def test_custom_owner_field(self):
        """Works with non-default owner_field name."""
        obj = MagicMock(created_by=self.client_user)
        self.assertTrue(check_object_permission(self.client_user, obj, owner_field="created_by"))
