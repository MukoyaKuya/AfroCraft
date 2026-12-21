"""Object-level ACL tests for protected media routes."""

from __future__ import annotations

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from security.models import UserReport
from tests.factories import (
    AdminUserFactory,
    CreatorUserFactory,
    ClientUserFactory,
    CreatorProfileFactory,
)


@pytest.fixture(autouse=True)
def _media_and_static(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
    settings.STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }


def _pdf(name: str = "certificate.pdf") -> SimpleUploadedFile:
    return SimpleUploadedFile(name, b"%PDF-1.4 test", content_type="application/pdf")


def _creator_media_url(file_field) -> str:
    """Build the protected URL path segment after /media/creators/documents/."""
    name = file_field.name
    prefix = "creators/documents/"
    assert name.startswith(prefix), name
    return reverse("protected_creators_media", kwargs={"path": name[len(prefix) :]})


def _reports_media_url(file_field) -> str:
    name = file_field.name
    prefix = "reports/"
    assert name.startswith(prefix), name
    return reverse("protected_reports_media", kwargs={"path": name[len(prefix) :]})


@pytest.mark.django_db
class TestCreatorDocumentsACL:
    def test_owner_can_download_qualification_certificate(self, client):
        owner = CreatorUserFactory()
        profile = CreatorProfileFactory(user=owner)
        profile.qualification_certificate = _pdf("degree.pdf")
        profile.save()

        client.force_login(owner)
        response = client.get(_creator_media_url(profile.qualification_certificate))

        assert response.status_code == 200

    def test_owner_can_download_document_stored_under_legacy_prefix(self, client):
        """Files uploaded before the creator rename keep their old storage names."""
        from django.core.files.base import ContentFile
        from django.core.files.storage import default_storage

        owner = CreatorUserFactory()
        profile = CreatorProfileFactory(user=owner)
        legacy_name = default_storage.save("lawyers/documents/law_degree/old.pdf", ContentFile(b"%PDF-1.4 old"))
        profile.qualification_certificate.name = legacy_name
        profile.save()

        client.force_login(owner)
        response = client.get(
            reverse("protected_creators_media", kwargs={"path": profile.qualification_document_path})
        )

        assert response.status_code == 200

    def test_other_authenticated_user_cannot_download_kyc(self, client):
        owner = CreatorUserFactory()
        profile = CreatorProfileFactory(user=owner)
        profile.qualification_certificate = _pdf("secret.pdf")
        profile.save()
        intruder = ClientUserFactory()

        client.force_login(intruder)
        response = client.get(_creator_media_url(profile.qualification_certificate))

        assert response.status_code == 404

    def test_staff_can_download_kyc(self, client):
        owner = CreatorUserFactory()
        profile = CreatorProfileFactory(user=owner)
        profile.qualification_certificate = _pdf("degree.pdf")
        profile.save()
        admin = AdminUserFactory()

        client.force_login(admin)
        response = client.get(_creator_media_url(profile.qualification_certificate))

        assert response.status_code == 200

    def test_anonymous_is_redirected_to_login(self, client):
        owner = CreatorUserFactory()
        profile = CreatorProfileFactory(user=owner)
        profile.qualification_certificate = _pdf("certificate.pdf")
        profile.save()

        response = client.get(_creator_media_url(profile.qualification_certificate))

        assert response.status_code == 302
        assert "/accounts/login/" in response.url or "login" in response.url.lower()

    def test_unknown_path_is_denied(self, client):
        owner = CreatorUserFactory()
        CreatorProfileFactory(user=owner)

        client.force_login(owner)
        response = client.get(
            reverse(
                "protected_creators_media",
                kwargs={"path": "qualifications/does-not-exist.pdf"},
            )
        )

        assert response.status_code == 404

    def test_path_traversal_is_denied(self, client):
        owner = CreatorUserFactory()
        CreatorProfileFactory(user=owner)

        client.force_login(owner)
        response = client.get(
            reverse(
                "protected_creators_media",
                kwargs={"path": "../secrets.txt"},
            )
        )

        assert response.status_code == 404


@pytest.mark.django_db
class TestReportsMediaACL:
    def test_reporter_can_download_evidence(self, client):
        reporter = ClientUserFactory()
        reported = CreatorUserFactory()
        report = UserReport.objects.create(
            reporter=reporter,
            reported_user=reported,
            category=UserReport.Category.SCAM,
            description="Suspicious activity",
            evidence_file=_pdf("evidence.pdf"),
        )

        client.force_login(reporter)
        response = client.get(_reports_media_url(report.evidence_file))

        assert response.status_code == 200

    def test_other_user_cannot_download_evidence(self, client):
        reporter = ClientUserFactory()
        reported = CreatorUserFactory()
        report = UserReport.objects.create(
            reporter=reporter,
            reported_user=reported,
            category=UserReport.Category.SCAM,
            description="Suspicious activity",
            evidence_file=_pdf("evidence.pdf"),
        )
        intruder = ClientUserFactory()

        client.force_login(intruder)
        response = client.get(_reports_media_url(report.evidence_file))

        assert response.status_code == 404

    def test_staff_can_download_evidence(self, client):
        reporter = ClientUserFactory()
        reported = CreatorUserFactory()
        report = UserReport.objects.create(
            reporter=reporter,
            reported_user=reported,
            category=UserReport.Category.OTHER,
            description="Needs review",
            evidence_file=_pdf("evidence.pdf"),
        )
        admin = AdminUserFactory()

        client.force_login(admin)
        response = client.get(_reports_media_url(report.evidence_file))

        assert response.status_code == 200
