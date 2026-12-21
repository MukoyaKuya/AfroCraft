"""Tests for the manual identity verification queue and pre-check pipeline."""
import pytest
from django.urls import reverse

from community.models import Notification
from identity.background_checks import perform_background_check
from profiles.models import CreatorProfile
from tests.factories import (
    AdminUserFactory,
    ClientUserFactory,
    CreatorProfileFactory,
)


@pytest.fixture(autouse=True)
def _plain_static_storage(settings):
    settings.STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }


def _pending_profile(**kwargs):
    return CreatorProfileFactory(
        is_verified=False,
        background_check_status=CreatorProfile.BackgroundCheckStatus.IN_PROGRESS,
        **kwargs,
    )


@pytest.mark.django_db
class TestBackgroundPreCheck:
    def test_creator_is_queued_for_manual_review_not_auto_verified(self):
        profile = CreatorProfileFactory(is_verified=False)

        result = perform_background_check(profile.pk)

        profile.refresh_from_db()
        assert result["status"] == "IN_PROGRESS"
        assert profile.background_check_status == CreatorProfile.BackgroundCheckStatus.IN_PROGRESS
        assert profile.is_verified is False

    def test_missing_profile_returns_error(self):
        result = perform_background_check(999999)
        assert result["status"] == "ERROR"


@pytest.mark.django_db
class TestAdminVerificationQueue:
    def test_non_superuser_denied(self, client):
        client.force_login(ClientUserFactory())

        response = client.get(reverse("admin_verifications"))

        assert response.status_code == 302
        assert "/portal/admin/login/" in response.url

    def test_pending_queue_lists_unverified_profiles(self, client):
        profile = _pending_profile()
        client.force_login(AdminUserFactory())

        response = client.get(reverse("admin_verifications"))

        assert response.status_code == 200
        assert profile.user.username in response.content.decode()

    def test_approve_marks_profile_verified_and_notifies(self, client):
        profile = _pending_profile()
        client.force_login(AdminUserFactory())

        response = client.post(
            reverse("admin_verifications"),
            data={"profile_id": profile.id, "action": "approve", "notes": "ID and portfolio checked"},
        )

        assert response.status_code == 302
        profile.refresh_from_db()
        assert profile.background_check_status == CreatorProfile.BackgroundCheckStatus.VERIFIED
        assert profile.is_verified is True
        assert profile.background_check_notes == "ID and portfolio checked"
        assert Notification.objects.filter(
            recipient=profile.user, title="Verification approved"
        ).exists()

    def test_reject_requires_notes(self, client):
        profile = _pending_profile()
        client.force_login(AdminUserFactory())

        response = client.post(
            reverse("admin_verifications"),
            data={"profile_id": profile.id, "action": "reject", "notes": ""},
        )

        assert response.status_code == 302
        profile.refresh_from_db()
        assert profile.background_check_status == CreatorProfile.BackgroundCheckStatus.IN_PROGRESS
        assert profile.is_verified is False

    def test_reject_with_notes_fails_profile_and_notifies(self, client):
        profile = _pending_profile()
        client.force_login(AdminUserFactory())

        response = client.post(
            reverse("admin_verifications"),
            data={
                "profile_id": profile.id,
                "action": "reject",
                "notes": "Certificate could not be validated",
            },
        )

        assert response.status_code == 302
        profile.refresh_from_db()
        assert profile.background_check_status == CreatorProfile.BackgroundCheckStatus.FAILED
        assert profile.is_verified is False
        assert profile.background_check_notes == "Certificate could not be validated"
        assert Notification.objects.filter(
            recipient=profile.user, title="Verification rejected"
        ).exists()
