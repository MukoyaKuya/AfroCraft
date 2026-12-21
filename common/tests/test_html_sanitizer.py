"""HTML sanitizer: strip dangerous markup before |safe rendering."""

from django.test import SimpleTestCase


class SanitizeRichHtmlTests(SimpleTestCase):
    def test_strips_script_tags(self):
        from common.html_sanitizer import sanitize_rich_html

        dirty = '<p>Hello</p><script>alert("xss")</script>'
        clean = sanitize_rich_html(dirty)
        self.assertIn("<p>Hello</p>", clean)
        self.assertNotIn("<script", clean.lower())
        self.assertNotIn("alert", clean)

    def test_strips_event_handlers(self):
        from common.html_sanitizer import sanitize_rich_html

        dirty = '<p onclick="alert(1)">Click</p><a href="javascript:alert(1)">x</a>'
        clean = sanitize_rich_html(dirty)
        self.assertNotIn("onclick", clean.lower())
        self.assertNotIn("javascript:", clean.lower())

    def test_allows_basic_formatting_tags(self):
        from common.html_sanitizer import sanitize_rich_html

        dirty = "<p><strong>Bold</strong> and <em>italic</em></p><ul><li>One</li></ul>"
        clean = sanitize_rich_html(dirty)
        self.assertIn("<strong>", clean)
        self.assertIn("<em>", clean)
        self.assertIn("<li>", clean)

    def test_none_and_empty(self):
        from common.html_sanitizer import sanitize_rich_html

        self.assertEqual(sanitize_rich_html(None), "")
        self.assertEqual(sanitize_rich_html(""), "")
