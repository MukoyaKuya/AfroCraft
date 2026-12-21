from types import SimpleNamespace

from django.contrib.auth.models import AnonymousUser
from django.test import SimpleTestCase

from sitewide.templatetags.media_filters import profile_image_or_default


class ProfileImageOrDefaultTests(SimpleTestCase):
    def test_accepts_creator_profile_objects(self):
        user = SimpleNamespace(
            is_authenticated=True,
            avatar_url="/media/creators/profiles/creator.jpg",
            get_full_name=lambda: "Amina Creator",
            username="amina",
        )
        creator_profile = SimpleNamespace(user=user)

        self.assertEqual(
            profile_image_or_default(creator_profile),
            "/media/creators/profiles/creator.jpg",
        )

    def test_anonymous_user_receives_default_avatar(self):
        self.assertIn(
            "seed=Guest",
            profile_image_or_default(AnonymousUser()),
        )

    def test_default_avatar_safely_encodes_display_name(self):
        user = SimpleNamespace(
            is_authenticated=True,
            avatar_url=None,
            get_full_name=lambda: "Amina & Partners",
            username="amina",
        )

        self.assertIn("seed=Amina%20%26%20Partners", profile_image_or_default(user))

    def test_broken_avatar_url_falls_back_to_default(self):
        class UserWithBrokenAvatar:
            is_authenticated = True
            username = "amina"

            def get_full_name(self):
                return "Amina Creator"

            @property
            def avatar_url(self):
                raise ValueError("The 'profile_image' attribute has no file associated with it.")

        self.assertIn("seed=Amina%20Creator", profile_image_or_default(UserWithBrokenAvatar()))
