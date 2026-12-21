#!/usr/bin/env python
"""
Profile the agencies directory page TTFB (Time To First Byte) before and
after template fragment caching.

Usage:
    cd /path/to/project
    export DJANGO_SETTINGS_MODULE=config.settings.test
    python tools/profile_agency_cache.py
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

from profiles.models import Agency
from profiles.selectors import AGENCY_CACHE_VERSION_KEY

# ── Helpers ──────────────────────────────────────────────────────────────────


def create_agencies(n: int):
    """Create ``n`` test agencies with varying attributes."""
    agencies = []
    skill_categories_pool = [
        "Web & App Development, UI/UX Design, Digital Marketing",
        "Graphic Design, Brand Identity, Packaging",
        "Content Writing, Copywriting, SEO",
        "AI & Data, Analytics Dashboards, Automation",
        "Audio Production, Podcasting, Voiceovers",
        "Video Editing & Animation, Graphic Design, Content Writing",
        "Cybersecurity, Cloud DevOps, Web Development",
        "E-Commerce, Shopify, Online Stores",
        "Business Consulting, Pitch Decks, Growth Strategy",
        "Virtual Assistance, Customer Support, Operations",
    ]
    cities = ["Nairobi", "Mombasa", "Kisumu", "Nakuru", "Eldoret", "Nairobi", "Nairobi", "Mombasa", "Nairobi", "Nairobi"]

    for i in range(n):
        name = f"Profiler Agency {i+1}"
        agency, _ = Agency.objects.get_or_create(
            name=name,
            defaults={
                "description": "A full-service agency providing end-to-end creative and digital solutions with a team of experienced creators.",
                "city": cities[i % len(cities)],
                "phone": f"+25470010{i:04d}",
                "email": f"agency{i+1:04d}@example.com",
                "skill_categories": skill_categories_pool[i % len(skill_categories_pool)],
                "is_verified": i % 3 != 0,
                "creator_count": (i % 20) + 3,
            },
        )
        agencies.append(agency)
    return len(agencies)


def _anon_request(url: str) -> tuple[float, int]:
    """
    Build a GET request to *url* and time the view, returning
    (ttfb_seconds, response_content_length).
    """
    factory = RequestFactory()
    request = factory.get(url)
    request.user = type("AnonUser", (object,), {
        "is_authenticated": False,
        "role": "",
        "username": "",
        "id": None,
    })()

    # Import the view function
    from profiles.views.directory import agencies_list_view

    start = time.perf_counter()
    response = agencies_list_view(request)
    elapsed = time.perf_counter() - start

    # Force content rendering so template fragment caching is exercised
    content = response.content
    return elapsed, len(content)


# ── Main ─────────────────────────────────────────────────────────────────────


def main():
    agency_count = create_agencies(60)
    print(f"[OK] Created {agency_count} test agencies\n")

    # URLs to test
    urls = {
        "Default (no filters)": reverse("agencies_list"),
        "Filter by location (Mombasa)": reverse("agencies_list") + "?location=Mombasa",
        "Filter by skill category (Branding)": reverse("agencies_list") + "?skill_category=Brand+Identity",
        "Search by name": reverse("agencies_list") + "?q=Profiler",
        "Sort by Highest Rated": reverse("agencies_list") + "?sort=rated",
        "Show all (verified_only=false)": reverse("agencies_list") + "?verified_only=false",
    }

    print(f"{'Scenario':<40} {'Cold (s)':>10} {'Warm (s)':>10} {'Speedup':>10}")
    print("-" * 72)

    total_cold = 0.0
    total_warm = 0.0

    for label, url in urls.items():
        # --- Cold run: purge cache ---
        django_cache.delete(AGENCY_CACHE_VERSION_KEY)
        django_cache.clear()

        cold_time, cold_size = _anon_request(url)
        total_cold += cold_time

        # --- Warm run: cache already populated by cold request ---
        warm_time, warm_size = _anon_request(url)
        total_warm += warm_time

        speedup = cold_time / warm_time if cold_time > 0 else float("inf")

        print(
            f"{label:<40} {cold_time:>8.4f}s  {warm_time:>8.4f}s  "
            f"{speedup:>5.1f}x    ({cold_size:,} bytes)"
        )

    print("-" * 72)
    print(
        f"{'TOTAL':<40} {total_cold:>8.4f}s  {total_warm:>8.4f}s  "
        f"{(total_cold / total_warm):>5.1f}x"
    )
    print()

    # --- Cache hit simulation (sequential requests) ---
    print("── Cache hit simulation (10 sequential requests to default URL) ──")
    url = reverse("agencies_list")

    django_cache.delete(AGENCY_CACHE_VERSION_KEY)
    django_cache.clear()

    times = []
    for i in range(10):
        if i == 0:
            django_cache.delete(AGENCY_CACHE_VERSION_KEY)
        t, _ = _anon_request(url)
        times.append(t)
        label = "cold — populating cache" if i == 0 else "warm — cache hit"
        print(f"  Request {i+1:>2}: {t:.4f}s ({label})")

    avg_warm = sum(times[1:]) / len(times[1:])
    print(
        f"\n  Cold:  {times[0]:.4f}s  |  Avg warm (9 runs): {avg_warm:.4f}s  |  "
        f"Speedup: {times[0] / avg_warm:.1f}x"
    )

    # Cleanup
    Agency.objects.filter(name__startswith="Profiler Agency").delete()
    remaining = Agency.objects.filter(name__startswith="Profiler Agency").count()
    print(f"\n[OK] Cleaned up test agencies ({remaining} remaining)")


if __name__ == "__main__":
    main()
