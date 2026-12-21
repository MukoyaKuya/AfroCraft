import json
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from ai_assistant.recommendations import infer_skill_category_from_text
from profiles.models import CreatorProfile
from users.models import User


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class AIRecommendationTests(TestCase):
    password = "StrongPass123!"

    def setUp(self):
        self.client_user = User.objects.create_user(
            username="ai_client",
            email="ai_client@example.com",
            password=self.password,
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.client.force_login(self.client_user)

    def create_creator(self, username, skill_category, rating=4.0, is_verified=True):
        creator = User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            password=self.password,
            first_name=username.title(),
            last_name="Creator",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        return CreatorProfile.objects.create(
            user=creator,
            skill_category=skill_category,
            is_verified=is_verified,
            rating=rating,
            hourly_rate=2500,
        )

    @override_settings(LOAD_TEST_AI_MOCK=True)
    def post_chat(self, message, ai_category):
        service_response = {
            "message": "Here is a suggested project scope. A verified creator can help you deliver it.",
            "category": ai_category,
            "is_in_scope": True,
            "language": "en",
        }

        with patch("ai_assistant.services.AIService") as mock_ai_service:
            mock_ai_service.return_value.get_response.return_value = service_response
            response = self.client.post(
                reverse("ai_chat_api"),
                data=json.dumps({"message": message}),
                content_type="application/json",
            )

        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_recommends_exact_skill_category_when_available(self):
        designer = self.create_creator("brand_designer", CreatorProfile.Skill.GRAPHIC_DESIGN, rating=4.8)
        self.create_creator("web_dev", CreatorProfile.Skill.WEB_DEV, rating=5.0)

        data = self.post_chat("I need a logo and brand identity for my bakery.", "GRAPHIC_DESIGN")

        self.assertEqual(data["category"], CreatorProfile.Skill.GRAPHIC_DESIGN)
        self.assertEqual(data["category_label"], "Graphic & Brand Identity")
        self.assertEqual(data["recommendations"][0]["id"], designer.id)
        self.assertEqual(data["recommendations"][0]["match_type"], "exact")

    def test_user_keywords_override_generic_ai_category(self):
        store_builder = self.create_creator("store_builder", CreatorProfile.Skill.COMMERCIAL, rating=4.6)

        data = self.post_chat("Can someone set up a Shopify online store for me?", "OTHER")

        self.assertEqual(data["category"], CreatorProfile.Skill.COMMERCIAL)
        self.assertEqual(data["recommendations"][0]["id"], store_builder.id)

    def test_infer_skill_category_prefers_specific_user_keywords(self):
        category = infer_skill_category_from_text(
            "I need a Figma prototype for my app.",
            "You may need some general help.",
            "OTHER",
        )

        self.assertEqual(category, CreatorProfile.Skill.UI_UX)

    def test_generic_category_without_keywords_recommends_nobody(self):
        self.assertIsNone(infer_skill_category_from_text("Hello there!", "Hi! How can I help?", "OTHER"))

    def test_recommends_exact_creator_for_web_dev(self):
        web_creator = self.create_creator("web_ninja", CreatorProfile.Skill.WEB_DEV, rating=4.9)
        self.create_creator("family_creator", CreatorProfile.Skill.GRAPHIC_DESIGN, rating=4.5)

        data = self.post_chat("I need a fullstack Django and React web application built with PostgreSQL.", "WEB_DEV")

        self.assertEqual(data["category"], CreatorProfile.Skill.WEB_DEV)
        self.assertEqual(data["category_label"], "Web & App Development")
        self.assertEqual(data["recommendations"][0]["id"], web_creator.id)
        self.assertEqual(data["recommendations"][0]["match_type"], "exact")
        self.assertIn("Showing verified creators", data["recommendation_note"])

    def test_recommends_exact_creator_for_ui_ux(self):
        ui_creator = self.create_creator("ui_designer", CreatorProfile.Skill.UI_UX, rating=4.95)

        data = self.post_chat("I need a Figma design system and mobile app prototype.", "UI_UX")

        self.assertEqual(data["category"], CreatorProfile.Skill.UI_UX)
        self.assertEqual(data["category_label"], "UI/UX & Product Design")
        self.assertEqual(data["recommendations"][0]["id"], ui_creator.id)
        self.assertEqual(data["recommendations"][0]["match_type"], "exact")

    def test_recommends_related_creator_for_ui_ux_when_exact_empty(self):
        graphic_creator = self.create_creator("graphic_artist", CreatorProfile.Skill.GRAPHIC_DESIGN, rating=4.8)

        data = self.post_chat("I need Figma wireframes for my startup.", "UI_UX")

        self.assertEqual(data["category"], CreatorProfile.Skill.UI_UX)
        self.assertEqual(data["recommendations"][0]["id"], graphic_creator.id)
        self.assertEqual(data["recommendations"][0]["match_type"], "related")
        self.assertIn("No exact UI/UX & Product Design creator", data["recommendation_note"])
