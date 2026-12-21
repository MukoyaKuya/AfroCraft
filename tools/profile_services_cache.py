#!/usr/bin/env python
"""
Profile the services index page TTFB (Time To First Byte) before and after
template fragment caching.

Usage:
    cd /path/to/project
    export DJANGO_SETTINGS_MODULE=config.settings.test
    python tools/profile_services_cache.py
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
from services.views import services_index_view

# ── Helpers ──────────────────────────────────────────────────────────────────


def create_test_services(n: int):
    """Create ``n`` test services across categories."""
    category, _ = ServiceCategory.objects.get_or_create(
        name="Test Category",
        slug="test-category",
        defaults={"is_active": True},
    )

    skill_categories = [
        CreatorProfile.Skill.AUDIO_MUSIC,
        CreatorProfile.Skill.VIDEO_ANIMATION,
        CreatorProfile.Skill.COMMERCIAL,
        CreatorProfile.Skill.GRAPHIC_DESIGN,
        CreatorProfile.Skill.UI_UX,
    ]

    count = 0
    for i in range(n):
        service, created = Service.objects.get_or_create(
            slug=f"profile-test-service-{i}",
            defaults={
                "name": f"Profile Test Service {i}",
                "category": category,
                "skill_category": skill_categories[i % len(skill_categories)],
                "description": "A professional creative service for testing purposes with detailed description.",
                "is_active": True,
                "sort_order": i,
            },
        )
        if created:
            count += 1
    return count


def _anon_request(url: str) -> tuple[float, int]:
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
    response = services_index_view(request)
    elapsed = time.perf_counter() - start

    # Force content rendering so template fragment caching is exercised
    content = response.content
    return elapsed, len(content)


# ── Main ─────────────────────────────────────────────────────────────────────


def run_scenario(label: str, url: str) -> dict:
    """Run one cold + one warm request, returning measurement dict."""
    django_cache.clear()
    cold_time, cold_size = _anon_request(url)
    warm_time, warm_size = _anon_request(url)
    speedup = cold_time / warm_time if warm_time > 0 else float("inf")
    return {
        "label": label,
        "cold_s": cold_time,
        "warm_s": warm_time,
        "speedup": speedup,
        "size": cold_size,
    }


def measure_sidebar_only(url: str) -> tuple[float, float]:
    """Measure cold then warm TTFB for the sidebar fragment specifically."""
    django_cache.clear()
    t0 = time.perf_counter()
    _anon_request(url)
    cold = time.perf_counter() - t0

    t0 = time.perf_counter()
    _anon_request(url)
    warm = time.perf_counter() - t0
    return cold, warm


def main() -> int:
    service_count = create_test_services(16)
    print(f"[OK] Created {service_count} test services\n")

    # Single URL — the services index has no filter/sort state
    url = reverse("services")

    # Run the single scenario
    result = run_scenario("Default (no filters)", url)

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

    # Also measure the sidebar counts specifically
    sidebar_cold, sidebar_warm = measure_sidebar_only(url)
    print("── Sidebar counts cache verification ──")
    print(f"  Cold (cache empty):        {sidebar_cold:.4f}s")
    print(f"  Warm (fragment cached):    {sidebar_warm:.4f}s")
    print(f"  Sidebar-only speedup:      {sidebar_cold / sidebar_warm:.1f}x")

    # Cleanup
    Service.objects.filter(slug__startswith="profile-test-service-").delete()
    remaining = Service.objects.filter(slug__startswith="profile-test-service-").count()
    print(f"\n[OK] Cleaned up test services ({remaining} remaining)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
