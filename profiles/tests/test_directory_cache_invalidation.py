"""
Tests for the creator directory template-fragment cache invalidation.

Verifies that the cache version is bumped when ``CreatorProfile`` instances
are created, updated, or deleted, and that the version is stable when no
changes occur.
"""

from django.core.cache import cache
from django.test import TestCase

from profiles.models import CreatorProfile
from profiles.selectors import DIRECTORY_CACHE_VERSION_KEY
from profiles.views.directory import _get_directory_cache_version
from users.models import User


class DirectoryCacheInvalidationTests(TestCase):
    """Integration tests for the cache-version-based invalidation."""

    def setUp(self):
        cache.delete(DIRECTORY_CACHE_VERSION_KEY)

    def _create_creator(self, username: str) -> CreatorProfile:
        user = User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            is_active=True,
            is_email_verified=True,
        )
        return CreatorProfile.objects.create(user=user)

    # ── Happy path: version bumps on create / update / delete ───────

    def test_version_bumps_on_create(self):
        v1 = _get_directory_cache_version()
        self._create_creator("alice")
        v2 = _get_directory_cache_version()
        self.assertEqual(v2, v1 + 1)

    def test_version_bumps_on_update(self):
        creator = self._create_creator("bob")
        v1 = _get_directory_cache_version()
        creator.bio = "Updated bio"
        creator.save()
        v2 = _get_directory_cache_version()
        self.assertEqual(v2, v1 + 1)

    def test_version_bumps_on_delete(self):
        creator = self._create_creator("carol")
        _get_directory_cache_version()  # ensure key exists
        v1 = _get_directory_cache_version()
        creator.delete()
        v2 = _get_directory_cache_version()
        self.assertEqual(v2, v1 + 1)

    def test_second_create_also_bumps(self):
        self._create_creator("dave")
        v1 = _get_directory_cache_version()
        self._create_creator("eve")
        v2 = _get_directory_cache_version()
        self.assertEqual(v2, v1 + 1)

    # ── Stability: no signal, no bump ─────────────────────────────

    def test_version_stable_when_no_change(self):
        v1 = _get_directory_cache_version()
        v2 = _get_directory_cache_version()
        v3 = _get_directory_cache_version()
        self.assertEqual(v1, v2)
        self.assertEqual(v2, v3)

    # ── Initial key creation ───────────────────────────────────────

    def test_first_call_creates_key_at_version_1(self):
        cache.delete(DIRECTORY_CACHE_VERSION_KEY)
        self.assertEqual(_get_directory_cache_version(), 1)

    def test_first_create_from_empty_starts_at_2(self):
        """When cache is empty and a profile is created, the signal tries
        to ``incr`` (which raises ``ValueError``) and falls back to ``set(2)``."""
        cache.delete(DIRECTORY_CACHE_VERSION_KEY)
        self._create_creator("frank")
        self.assertEqual(_get_directory_cache_version(), 2)
