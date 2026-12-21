from django.test import TestCase


class SmokeTest(TestCase):
    def test_smoke(self):
        """Basic smoke test to ensure test discovery works."""
        self.assertTrue(True)
