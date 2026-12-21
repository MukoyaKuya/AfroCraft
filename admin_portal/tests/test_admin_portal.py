import pytest
from django.test import override_settings
from django.urls import reverse

from payments.models import Payout
from profiles.models import Agency
from tests.factories import (
    DEFAULT_PASSWORD,
    AdminUserFactory,
    AgencyFactory,
    ClientUserFactory,
    PayoutFactory,
)


@pytest.fixture(autouse=True)
def _plain_static_storage(settings):
    settings.STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }


@pytest.mark.django_db
class TestAdminAccess:
    def test_non_superuser_denied_dashboard(self, client):
        user = ClientUserFactory(username="regular_user")
        client.force_login(user)

        response = client.get(reverse("admin_dashboard"))

        assert response.status_code == 302
        assert "/portal/admin/login/" in response.url

    def test_superuser_can_open_dashboard(self, client):
        admin = AdminUserFactory(username="portal_admin")
        client.force_login(admin)

        response = client.get(reverse("admin_dashboard"))

        assert response.status_code == 200


@pytest.mark.django_db
class TestAdminLogin:
    def test_login_by_email_username_fallback(self, client):
        AdminUserFactory(
            username="portal_admin2",
            email="portal_admin2@example.com",
            password=DEFAULT_PASSWORD,
        )

        response = client.post(
            reverse("admin_login"),
            data={
                "username": "portal_admin2@example.com",
                "password": DEFAULT_PASSWORD,
            },
        )

        assert response.status_code == 302
        assert response.url == reverse("admin_dashboard")

    def test_non_superuser_login_denied(self, client):
        ClientUserFactory(
            username="wannabe_admin",
            email="wannabe@example.com",
            password=DEFAULT_PASSWORD,
        )

        response = client.post(
            reverse("admin_login"),
            data={"username": "wannabe@example.com", "password": DEFAULT_PASSWORD},
        )

        assert response.status_code == 200
        assert b"admins only" in response.content.lower()

    @override_settings(RATELIMIT_ENABLE=True)
    def test_login_rate_limited_after_burst(self, client):
        url = reverse("admin_login")
        payload = {"username": "nosuch", "password": "wrong-password"}

        for _ in range(5):
            response = client.post(url, data=payload)
            assert response.status_code == 200

        limited = client.post(url, data=payload)
        assert limited.status_code == 429


@pytest.mark.django_db
class TestAdminPayouts:
    def test_approve_pending_payout(self, client):
        admin = AdminUserFactory()
        payout = PayoutFactory(status=Payout.Status.PENDING)
        client.force_login(admin)

        response = client.post(
            reverse("admin_payouts"),
            data={"payout_id": payout.id, "action": "approve"},
        )

        assert response.status_code == 302
        payout.refresh_from_db()
        assert payout.status == Payout.Status.PROCESSED

    def test_reject_pending_payout(self, client):
        admin = AdminUserFactory()
        payout = PayoutFactory(status=Payout.Status.PENDING)
        client.force_login(admin)

        response = client.post(
            reverse("admin_payouts"),
            data={"payout_id": payout.id, "action": "reject"},
        )

        assert response.status_code == 302
        payout.refresh_from_db()
        assert payout.status == Payout.Status.REJECTED

    def test_non_pending_payout_unchanged(self, client):
        admin = AdminUserFactory()
        payout = PayoutFactory(status=Payout.Status.PROCESSED)
        client.force_login(admin)

        response = client.post(
            reverse("admin_payouts"),
            data={"payout_id": payout.id, "action": "reject"},
        )

        assert response.status_code == 302
        payout.refresh_from_db()
        assert payout.status == Payout.Status.PROCESSED


@pytest.mark.django_db
class TestAdminAgencies:
    def test_approve_agency(self, client):
        admin = AdminUserFactory()
        agency = AgencyFactory(is_verified=False)
        client.force_login(admin)

        response = client.post(
            reverse("admin_agencies"),
            data={"agency_id": agency.id, "action": "approve"},
        )

        assert response.status_code == 302
        agency.refresh_from_db()
        assert agency.is_verified is True

    def test_reject_agency_deletes(self, client):
        admin = AdminUserFactory()
        agency = AgencyFactory(name="Doomed Agency", is_verified=False)
        agency_id = agency.id
        client.force_login(admin)

        response = client.post(
            reverse("admin_agencies"),
            data={"agency_id": agency_id, "action": "reject"},
        )

        assert response.status_code == 302
        assert not Agency.objects.filter(id=agency_id).exists()
