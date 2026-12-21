"""Tests for profiles models — CreatorProfile and Agency."""
from django.contrib.auth import get_user_model
from django.test import TestCase

from profiles.models import Agency, CreatorProfile

User = get_user_model()


class TestCreatorProfileModel(TestCase):
    """Tests for CreatorProfile model fields, properties, and constraints."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="profiletest", email="profile@example.com",
            password="testpass123", role=User.Role.CREATOR,
        )

    def test_create_creator_profile(self):
        profile = CreatorProfile.objects.create(
            user=self.user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
        )
        self.assertEqual(profile.city, CreatorProfile.County.NAIROBI)
        self.assertEqual(profile.skill_category, CreatorProfile.Skill.GRAPHIC_DESIGN)
        self.assertFalse(profile.is_verified)

    def test_get_city_display(self):
        profile = CreatorProfile.objects.create(
            user=self.user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
        )
        self.assertEqual(profile.get_city_display(), "Nairobi")

    def test_get_skill_category_display(self):
        profile = CreatorProfile.objects.create(
            user=self.user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.VIDEO_ANIMATION,
        )
        self.assertEqual(profile.get_skill_category_display(), "Video Editing & Animation")

    def test_default_rating_and_review_count(self):
        profile = CreatorProfile.objects.create(
            user=self.user,
            city=CreatorProfile.County.MOMBASA,
            skill_category=CreatorProfile.Skill.COMMERCIAL,
        )
        # New profiles start with a neutral 2.0 "cold start" rating.
        self.assertEqual(profile.rating, 2.0)
        self.assertEqual(profile.review_count, 0)

    def test_str_representation(self):
        profile = CreatorProfile.objects.create(
            user=self.user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
        )
        self.assertIn(self.user.username, str(profile))

    def test_verified_flag(self):
        profile = CreatorProfile.objects.create(
            user=self.user,
            city=CreatorProfile.County.KISUMU,
            skill_category=CreatorProfile.Skill.UI_UX,
            is_verified=True,
        )
        self.assertTrue(profile.is_verified)

    def test_hourly_rate_default(self):
        profile = CreatorProfile.objects.create(
            user=self.user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
        )
        # Default hourly_rate may be 0 or None depending on model definition
        self.assertIsNotNone(profile.hourly_rate)


class TestAgencyModel(TestCase):
    """Tests for Agency model."""

    def test_create_agency(self):
        agency = Agency.objects.create(
            name="Test Agency LLP",
            email="agency@example.com",
            city="Nairobi",
        )
        self.assertEqual(agency.name, "Test Agency LLP")
        self.assertFalse(agency.is_verified)

    def test_agency_str(self):
        agency = Agency.objects.create(
            name="Kenya Legal Associates",
            email="kla@example.com",
            city="Nairobi",
        )
        self.assertIn("Kenya Legal Associates", str(agency))

    def test_agency_verified_flag(self):
        agency = Agency.objects.create(
            name="Verified Agency",
            email="verified@example.com",
            city="Mombasa",
            is_verified=True,
        )
        self.assertTrue(agency.is_verified)
