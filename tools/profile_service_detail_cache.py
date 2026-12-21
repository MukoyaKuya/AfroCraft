#!/usr/bin/env python
"""
Profile the service detail page TTFB (Time To First Byte) before and after
template fragment caching on both sidebars.

Usage:
    cd /path/to/project
    export DJANGO_SETTINGS_MODULE=config.settings.test
    python tools/profile_service_detail_cache.py
"""

import os
import sys
import time

_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")

import django
from django.core.cache import cache as django_cache
from django.test import RequestFactory
from django.urls import reverse

django.setup()

from profiles.models import CreatorProfile
from services.models import Service, ServiceCategory
from services.views import service_detail_view

# ── Helpers ──────────────────────────────────────────────────────────────────


def create_test_service() -> str:
    """Create a single active test service and return its slug."""
    category, _ = ServiceCategory.objects.get_or_create(
        name="Test Category",
        slug="test-category",
        defaults={"is_active": True},
    )

    service, _ = Service.objects.get_or_create(
        slug="profile-test-service-detail",
        defaults={
            "name": "Profile Test Service Detail",
            "category": category,
            "skill_category": CreatorProfile.Skill.COMMERCIAL,
            "description": "A professional creative service for profile testing with detailed description.",
            "about_text": "This is a detailed description of our profile test service for benchmarking purposes.",
            "is_active": True,
            "sort_order": 1,
        },
    )
    return service.slug


def _anon_request(url: str, slug: str) -> tuple[float, int]:
    """Build a GET request to *url* and time the view, returning (ttfb_seconds, response_content_length)."""
    factory = RequestFactory()
    request = factory.get(url)
    request.user = type("AnonUser", (object,), {
        "is_authenticated": False,
        "role": "",
        "username": "",
        "id": None,
    })()

    start = time.perf_counter()
    response = service_detail_view(request, slug=slug)
    elapsed = time.perf_counter() - start

    # Force content rendering so template fragment caching is exercised
    content = response.content
    return elapsed, len(content)


# ── Main ─────────────────────────────────────────────────────────────────────


def run_scenario(label: str, url: str, slug: str) -> dict:
    """Run one cold + one warm request, returning measurement dict."""
    django_cache.clear()
    cold_time, cold_size = _anon_request(url, slug)
    warm_time, warm_size = _anon_request(url, slug)
    speedup = cold_time / warm_time if warm_time > 0 else float("inf")
    return {
        "label": label,
        "cold_s": cold_time,
        "warm_s": warm_time,
        "speedup": speedup,
        "size": cold_size,
    }


def main() -> int:
    slug = create_test_service()
    print(f"[OK] Created test service: {slug}\n")

    # Build the URL for the service detail page
    url = reverse("service_detail", kwargs={"slug": slug})

    # Run the single scenario
    result = run_scenario("Default (no filters)", url, slug)

    # Output in the standard table format that parse_speedup_table() expects
    print(f"{'Scenario':<40} {'Cold (s)':>10} {'Warm (s)':>10} {'Speedup':>10}")
    print("-" * 72)
    print(
        f"{result['label']:<40} {result['cold_s']:>8.4f}s  {result['warm_s']:>8.4f}s  "
        f"{result['speedup']:>5.1f}x    ({result['size']:,} bytes)"
    )
    print("-" * 72)
    print(
        f"{'TOTAL':<40} {result['cold_s']:>8.4f}s  {result['warm_s']:>8.4f}s  "
        f"{result['speedup']:>5.1f}x"
    )
    print()

    # Cleanup
    Service.objects.filter(slug__startswith="profile-test-service-").delete()
    remaining = Service.objects.filter(slug__startswith="profile-test-service-").count()
    print(f"[OK] Cleaned up test services ({remaining} remaining)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
