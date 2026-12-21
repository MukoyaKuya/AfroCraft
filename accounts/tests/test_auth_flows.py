from unittest.mock import patch

import pytest
from django.urls import reverse

from profiles.models import CreatorProfile
from tests.factories import (
    DEFAULT_PASSWORD,
    CreatorUserFactory,
    ClientUserFactory,
    CreatorProfileFactory,
)
from users.models import User


@pytest.fixture(autouse=True)
def _plain_static_storage(settings):
    """Manifest static storage breaks template renders without collectstatic."""
    settings.STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }


@pytest.mark.django_db
class TestClientRegistration:
    @patch("threading.Thread.start")
    def test_client_register_creates_user_and_redirects(self, _mock_thread, client):
        response = client.post(
            reverse("client_register"),
            data={
                "first_name": "Amina",
                "last_name": "Client",
                "username": "amina_new",
                "email": "amina_new@example.com",
                "password": DEFAULT_PASSWORD,
                "password2": DEFAULT_PASSWORD,
            },
        )

        assert response.status_code == 302
        assert response.url == reverse("creators_directory")
        user = User.objects.get(username="amina_new")
        assert user.role == User.Role.CLIENT
        assert user.email_verification_token


@pytest.mark.django_db
class TestCreatorRegistration:
    @patch("threading.Thread.start")
    def test_creator_register_redirects_to_profile_setup(self, _mock_thread, client):
        response = client.post(
            reverse("creator_register"),
            data={
                "first_name": "Brian",
                "last_name": "Creator",
                "username": "brian_new",
                "email": "brian_new@example.com",
                "password": DEFAULT_PASSWORD,
                "password2": DEFAULT_PASSWORD,
            },
        )

        assert response.status_code == 302
        assert response.url == reverse("creator_profile_setup")
        assert User.objects.filter(username="brian_new", role=User.Role.CREATOR).exists()


@pytest.mark.django_db
class TestClientLogin:
    def test_login_rejects_wrong_role(self, client):
        CreatorUserFactory(username="adv_login", password=DEFAULT_PASSWORD)

        response = client.post(
            reverse("client_login"),
            data={"username": "adv_login", "password": DEFAULT_PASSWORD},
        )

        assert response.status_code == 200
        assert b"creator login" in response.content.lower()

    def test_login_rejects_invalid_credentials(self, client):
        ClientUserFactory(username="cli_login", password=DEFAULT_PASSWORD)

        response = client.post(
            reverse("client_login"),
            data={"username": "cli_login", "password": "WrongPass123!"},
        )

        assert response.status_code == 200
        assert b"invalid username or password" in response.content.lower()


@pytest.mark.django_db
class TestCreatorLogin:
    def test_agency_admin_can_sign_in_via_creator_login(self, client):
        ClientUserFactory(username="agency_login", password=DEFAULT_PASSWORD)
        User.objects.filter(username="agency_login").update(role=User.Role.AGENCY_ADMIN)

        response = client.post(
            reverse("creator_login"),
            data={"username": "agency_login", "password": DEFAULT_PASSWORD},
        )

        assert response.status_code == 302
        assert response.url == reverse("agency_dashboard")


@pytest.mark.django_db
class TestEmailVerification:
    def test_valid_token_verifies_email(self, client):
        user = ClientUserFactory(
            username="verify_me",
            is_email_verified=False,
            email_verification_token="valid-token-abc",
        )

        response = client.get(reverse("verify_email", kwargs={"token": "valid-token-abc"}))

        assert response.status_code == 302
        user.refresh_from_db()
        assert user.is_email_verified is True
        assert user.email_verification_token is None

    def test_invalid_token_redirects_home(self, client):
        response = client.get(reverse("verify_email", kwargs={"token": "no-such-token"}))

        assert response.status_code == 302
        assert response.url == reverse("home")


@pytest.mark.django_db
class TestCreatorProfileSetup:
    def test_creates_creator_profile(self, client):
        user = CreatorUserFactory(username="setup_adv")
        client.force_login(user)

        response = client.post(
            reverse("creator_profile_setup"),
            data={
                "city": CreatorProfile.County.NAIROBI,
                "skill_category": CreatorProfile.Skill.GRAPHIC_DESIGN,
                "bio": "Family law specialist.",
                "phone": "+254711111111",
                "years_of_experience": "5",
                "projects_completed": "10",
                "education": "UoN",
                "hourly_rate": "5000",
                "languages": "English, Swahili",
            },
        )

        assert response.status_code == 302
        assert CreatorProfile.objects.filter(user=user).exists()

    def test_non_creator_is_redirected(self, client):
        user = ClientUserFactory(username="not_adv")
        client.force_login(user)

        response = client.get(reverse("creator_profile_setup"))

        assert response.status_code == 302
        assert response.url in (reverse("creators_directory"), reverse("creators_directory"))

    def test_existing_profile_redirects(self, client):
        profile = CreatorProfileFactory()
        client.force_login(profile.user)

        response = client.get(reverse("creator_profile_setup"))

        assert response.status_code == 302
        assert response.url in (reverse("creators_directory"), reverse("creators_directory"))
