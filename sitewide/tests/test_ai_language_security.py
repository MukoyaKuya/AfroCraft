from django.test import SimpleTestCase

from ai_assistant.security import (
    detect_preferred_language,
    out_of_scope_fallback_message,
    validate_ai_response,
)


class AILanguageSecurityTests(SimpleTestCase):
    def test_detects_swahili_language_hints(self):
        self.assertEqual(detect_preferred_language("Niaje? Nataka kutengeneza tovuti."), "sw")
        self.assertEqual(detect_preferred_language("I need a new website."), "en")

    def test_out_of_scope_fallback_can_be_swahili(self):
        message = out_of_scope_fallback_message("sw")

        self.assertIn("Samahani", message)
        self.assertIn("Ujuzi.Space", message)

    def test_validate_out_of_scope_response_preserves_model_language(self):
        response = validate_ai_response({
            "message": "Samahani, naweza kusaidia miradi ya ubunifu pekee.",
            "category": "OTHER",
            "is_in_scope": False,
            "language": "sw",
        }, "Niaje?")

        self.assertFalse(response["is_in_scope"])
        self.assertEqual(response["category"], None)
        self.assertEqual(response["language"], "sw")
        self.assertIn("Samahani", response["message"])

    def test_validate_out_of_scope_response_uses_current_message_language(self):
        response = validate_ai_response({
            "message": "Habari, karibu! Tafadhali eleza mradi wako.",
            "category": "OTHER",
            "is_in_scope": False,
            "language": "sw",
        }, "Hello")

        self.assertFalse(response["is_in_scope"])
        self.assertEqual(response["language"], "en")
        self.assertIn("I can only help", response["message"])

    def test_validate_out_of_scope_response_uses_swahili_fallback_when_message_missing(self):
        response = validate_ai_response({
            "category": "OTHER",
            "is_in_scope": False,
        }, "Niaje?")

        self.assertFalse(response["is_in_scope"])
        self.assertIn("Samahani", response["message"])

    def test_validate_in_scope_response_drops_unknown_category(self):
        response = validate_ai_response({
            "message": "Here is a scope for your website.",
            "category": "UNKNOWN",
            "is_in_scope": True,
        }, "I need a website.")

        self.assertEqual(response["category"], None)
