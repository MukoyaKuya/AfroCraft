from django.contrib.auth.models import AnonymousUser
from django.contrib.messages import constants
from django.contrib.messages.storage.base import Message
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase


class FlashMessageEscapingTests(TestCase):
    def test_flash_messages_are_html_escaped(self):
        """Messages often interpolate user input (agency names, job titles),
        so base.html must not mark them safe."""
        request = RequestFactory().get("/")
        request.user = AnonymousUser()
        payload = '<img src=x onerror="alert(1)">'

        html = render_to_string(
            "base.html",
            {"messages": [Message(constants.SUCCESS, f"'{payload}' has been verified.")]},
            request=request,
        )

        self.assertNotIn(payload, html)
        self.assertIn("&lt;img src=x onerror=&quot;alert(1)&quot;&gt;", html)
