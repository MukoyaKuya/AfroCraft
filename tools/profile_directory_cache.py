#!/usr/bin/env python
"""
Profile the creator directory page TTFB (Time To First Byte) before and after
template fragment caching.

Usage:
    cd /path/to/project
    export DJANGO_SETTINGS_MODULE=config.settings.test
    python tools/profile_directory_cache.py
"""

import os
import sys
import time

# Ensure the project root is on sys.path so ``import config`` works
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
from profiles.selectors import DIRECTORY_CACHE_VERSION_KEY
from profiles.views.directory import creator_directory_view
from users.models import User

# ── Helpers ──────────────────────────────────────────────────────────────────


def create_profiles(n: int):
    """Create ``n`` test creator profiles."""
    profiles = []
    for i in range(n):
        username = f"profiler_creator_{i:04d}"
        user, _ = User.objects.get_or_create(
            username=username,
            defaults={
                "email": f"{username}@example.com",
                "role": User.Role.CREATOR,
                "is_active": True,
                "is_email_verified": True,
            },
        )
        profile, _ = CreatorProfile.objects.get_or_create(
            user=user,
            defaults={
                "bio": "Professional creator with extensive experience in various skill categories.",
                "skill_category": CreatorProfile.Skill.GRAPHIC_DESIGN,
                "city": CreatorProfile.County.NAIROBI,
                "rating": 4.0 + (i % 10) * 0.1,
                "hourly_rate": 2000 + (i * 50) % 15000,
                "years_of_experience": (i % 20) + 1,
                "is_verified": i % 3 != 0,
            },
        )
        profiles.append(profile)
    return len(profiles)


def time_request(url: str) -> float:
    """Time a single request to the directory view, returning TTFB in seconds."""
    factory = RequestFactory()
    request = factory.get(url)
    request.user = _anon_user()

    start = time.perf_counter()
    response = creator_directory_view(request)
    elapsed = time.perf_counter() - start

    # Force content rendering so template fragment caching is exercised
    content = response.content
    return elapsed, len(content)


def _anon_user():
    """Return an anonymous user (not authenticated)."""
    return type("AnonUser", (object,), {
        "is_authenticated": False,
        "role": "",
        "username": "",
        "id": None,
    })()


# ── Main ─────────────────────────────────────────────────────────────────────


def main():
    profile_count = create_profiles(100)
    print(f"[OK] Created {profile_count} test creator profiles\n")

    # URLs to test
    urls = {
        "Default (no filters)": reverse("creators_directory"),
        "Filter by city (Mombasa)": reverse("creators_directory") + "?city=MOMBASA",
        "Filter by skill category (Video)": reverse("creators_directory") + "?skill_category=VIDEO_ANIMATION",
        "Search by name": reverse("creators_directory") + "?search=profiler",
        "Sort by experience": reverse("creators_directory") + "?sort=experience",
        "Page 2": reverse("creators_directory") + "?page=2",
    }

    print(f"{'Scenario':<35} {'Cold (s)':>10} {'Warm (s)':>10} {'Speedup':>10}")
    print("-" * 65)

    total_cold = 0.0
    total_warm = 0.0

    for label, url in urls.items():
        # --- Cold run: ensure cache is empty ---
        for key in [DIRECTORY_CACHE_VERSION_KEY]:
            django_cache.delete(key)
        django_cache.clear()

        cold_time, cold_size = time_request(url)
        total_cold += cold_time

        # --- Warm run: cache already populated by the cold run ---
        warm_time, warm_size = time_request(url)
        total_warm += warm_time

        speedup = cold_time / warm_time if cold_time > 0 else float("inf")

        print(
            f"{label:<35} {cold_time:>8.4f}s  {warm_time:>8.4f}s  "
            f"{speedup:>5.1f}x    ({cold_size:,} bytes)"
        )

    print("-" * 65)
    print(
        f"{'TOTAL':<35} {total_cold:>8.4f}s  {total_warm:>8.4f}s  "
        f"{(total_cold / total_warm):>5.1f}x"
    )
    print()

    # --- Cache hit ratio simulation ---
    print("── Cache hit simulation (sequential requests for the same URL) ──")
    url = urls["Default (no filters)"]

    django_cache.delete(DIRECTORY_CACHE_VERSION_KEY)
    django_cache.clear()

    times = []
    for i in range(10):
        if i == 0:
            django_cache.delete(DIRECTORY_CACHE_VERSION_KEY)
        t, _ = time_request(url)
        times.append(t)
        print(f"  Request {i+1:>2}: {t:.4f}s {'(cold — populating cache)' if i == 0 else '(warm — cache hit)'}")

    avg_warm = sum(times[1:]) / len(times[1:])
    print(f"\n  Cold: {times[0]:.4f}s  |  Avg warm (9 runs): {avg_warm:.4f}s  |  "
          f"Speedup: {times[0] / avg_warm:.1f}x")

    # Cleanup
    User.objects.filter(username__startswith="profiler_creator_").delete()


if __name__ == "__main__":
    main()
