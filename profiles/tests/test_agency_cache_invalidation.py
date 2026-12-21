"""
Tests for the agencies directory template-fragment cache invalidation.

Verifies that the cache version is bumped when ``Agency`` instances
are created, updated, or deleted, and that the version is stable when
no changes occur.
"""

from django.core.cache import cache
from django.test import TestCase

from profiles.models import Agency
from profiles.selectors import AGENCY_CACHE_VERSION_KEY
from profiles.views.directory import _get_agency_cache_version


class AgencyCacheInvalidationTests(TestCase):
    """Integration tests for the agency cache-version-based invalidation."""

    def setUp(self):
        cache.delete(AGENCY_CACHE_VERSION_KEY)

    def _create_agency(self, name: str) -> Agency:
        return Agency.objects.create(
            name=name,
            email=f"{name.lower()}@example.com",
        )

    # ── Happy path: version bumps on create / update / delete ───────

    def test_version_bumps_on_create(self):
        v1 = _get_agency_cache_version()
        self._create_agency("Alpha & Associates")
        v2 = _get_agency_cache_version()
        self.assertEqual(v2, v1 + 1)

    def test_version_bumps_on_update(self):
        agency = self._create_agency("Beta Agency")
        v1 = _get_agency_cache_version()
        agency.description = "Updated description"
        agency.save()
        v2 = _get_agency_cache_version()
        self.assertEqual(v2, v1 + 1)

    def test_version_bumps_on_delete(self):
        agency = self._create_agency("Gamma Legal")
        _get_agency_cache_version()  # ensure key exists
        v1 = _get_agency_cache_version()
        agency.delete()
        v2 = _get_agency_cache_version()
        self.assertEqual(v2, v1 + 1)

    def test_second_create_also_bumps(self):
        self._create_agency("Delta LLP")
        v1 = _get_agency_cache_version()
        self._create_agency("Epsilon & Co")
        v2 = _get_agency_cache_version()
        self.assertEqual(v2, v1 + 1)

    # ── Stability: no signal, no bump ─────────────────────────────

    def test_version_stable_when_no_change(self):
        v1 = _get_agency_cache_version()
        v2 = _get_agency_cache_version()
        v3 = _get_agency_cache_version()
        self.assertEqual(v1, v2)
        self.assertEqual(v2, v3)

    # ── Initial key creation ───────────────────────────────────────

    def test_first_call_creates_key_at_version_1(self):
        cache.delete(AGENCY_CACHE_VERSION_KEY)
        self.assertEqual(_get_agency_cache_version(), 1)

    def test_first_create_from_empty_starts_at_2(self):
        cache.delete(AGENCY_CACHE_VERSION_KEY)
        self._create_agency("Zeta Group")
        self.assertEqual(_get_agency_cache_version(), 2)
