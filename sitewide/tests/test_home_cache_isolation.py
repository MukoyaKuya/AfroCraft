"""Home page must not leak one user's HTML to another via the page cache."""

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from profiles.models import CreatorProfile
from users.models import User


@override_settings(
    CACHES={
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "home-cache-isolation",
        }
    }
)
class HomePageCacheIsolationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client_user = User.objects.create_user(
            username="home_client",
            email="home-client@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            first_name="Lorna",
            last_name="Client",
            is_email_verified=True,
        )
        self.creator_user = User.objects.create_user(
            username="home_creator",
            email="home-creator@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            first_name="Amos",
            last_name="Creator",
            is_email_verified=True,
        )
        CreatorProfile.objects.create(
            user=self.creator_user,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            city=CreatorProfile.County.NAIROBI,
            is_verified=True,
            hourly_rate=5000,
        )

    def test_creator_home_not_served_cached_client_page(self):
        """
        After a client hits /, a creator clicking Home (logo → /) must
        redirect to their dashboard — never get another account's homepage.
        """
        self.client.force_login(self.client_user)
        client_response = self.client.get(reverse("home"))
        self.assertEqual(client_response.status_code, 200)
        self.assertContains(client_response, "Lorna")

        self.client.force_login(self.creator_user)
        creator_response = self.client.get(reverse("home"))

        self.assertEqual(creator_response.status_code, 302)
        self.assertEqual(creator_response.url, reverse("dashboard"))
        body = creator_response.content.decode("utf-8", errors="ignore")
        self.assertNotIn("Lorna", body)
