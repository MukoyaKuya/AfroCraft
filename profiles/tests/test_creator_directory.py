from django.test import TestCase
from django.urls import reverse

from profiles.models import CreatorProfile
from users.models import User


class CreatorDirectoryTests(TestCase):
    def create_profile(
        self,
        username,
        *,
        role=User.Role.CREATOR,
        is_active=True,
        is_verified=False,
        city=CreatorProfile.County.NAIROBI,
    ):
        user = User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            password="StrongPass123!",
            role=role,
            is_active=is_active,
            is_email_verified=True,
        )
        return CreatorProfile.objects.create(
            user=user,
            city=city,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            rating=4.0,
            is_verified=is_verified,
        )

    def test_creators_tab_lists_active_registered_creators(self):
        verified = self.create_profile("verified_creator", is_verified=True)
        unverified = self.create_profile("registered_creator", is_verified=False)
        self.create_profile("inactive_creator", is_active=False, is_verified=True)

        response = self.client.get(reverse("creators_directory"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["creators"].paginator.count, 2)
        listed_ids = {profile.pk for profile in response.context["creators"].object_list}
        self.assertEqual(listed_ids, {verified.pk, unverified.pk})

    def test_creator_cards_render_county_color_code(self):
        self.create_profile("kisumu_creator", city=CreatorProfile.County.KISUMU)

        response = self.client.get(reverse("creators_directory"))

        self.assertContains(response, "linear-gradient")
        self.assertContains(response, "Kisumu")
        self.assertNotContains(response, "uppercase tracking-wide text-slate-700")

    def test_directory_and_detail_render_for_real_hostnames(self):
        """Regression: these views once redirected to themselves for any host
        other than Django's ``testserver``, looping forever in real browsers."""
        profile = self.create_profile("host_creator", is_verified=True)
        client_user = User.objects.create_user(
            username="host_client",
            email="host_client@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.client.force_login(client_user)

        for url in (
            reverse("creators_directory"),
            reverse("creators_directory") + "?search=design",
            reverse("creator_detail", args=[profile.pk]),
        ):
            with self.subTest(url=url):
                response = self.client.get(url, HTTP_HOST="localhost")
                self.assertEqual(response.status_code, 200)
