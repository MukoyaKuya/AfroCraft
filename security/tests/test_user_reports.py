"""User report submission and access tests."""

from __future__ import annotations

import pytest
from django.urls import reverse

from security.models import UserReport
from tests.factories import (
    CreatorUserFactory,
    ClientUserFactory,
    UserReportFactory,
)


@pytest.fixture(autouse=True)
def _plain_static_storage(settings):
    settings.STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }


@pytest.mark.django_db
class TestReportUserView:
    def test_anonymous_redirected_to_login(self, client):
        target = CreatorUserFactory()
        response = client.get(reverse("report_user", kwargs={"user_id": target.pk}))
        assert response.status_code == 302
        assert "login" in response.url.lower()

    def test_cannot_report_self(self, client):
        user = ClientUserFactory()
        client.force_login(user)

        response = client.get(reverse("report_user", kwargs={"user_id": user.pk}))

        assert response.status_code == 302
        assert response.url == reverse("dashboard")
        assert UserReport.objects.count() == 0

    def test_client_can_submit_report(self, client):
        reporter = ClientUserFactory()
        target = CreatorUserFactory()
        client.force_login(reporter)

        response = client.post(
            reverse("report_user", kwargs={"user_id": target.pk}),
            data={
                "category": UserReport.Category.UNPROFESSIONAL,
                "description": "Missed scheduled calls repeatedly without notice.",
            },
        )

        assert response.status_code == 302
        assert response.url == reverse("dashboard")
        report = UserReport.objects.get()
        assert report.reporter_id == reporter.pk
        assert report.reported_user_id == target.pk
        assert report.category == UserReport.Category.UNPROFESSIONAL

    def test_factory_creates_report(self):
        report = UserReportFactory()
        assert report.pk
        assert report.reporter_id != report.reported_user_id
