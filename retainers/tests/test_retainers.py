"""Retainer plan and subscription behavior tests."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest
from django.urls import reverse
from django.utils import timezone

from retainers.models import RetainerPlan, RetainerSubscription
from retainers.tasks import expire_retainer_subscriptions
from tests.factories import (
    CreatorUserFactory,
    ClientUserFactory,
    CreatorProfileFactory,
    RetainerPlanFactory,
    RetainerSubscriptionFactory,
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
class TestRetainerPlansView:
    def test_client_sees_active_plans(self, client):
        creator = CreatorUserFactory()
        profile = CreatorProfileFactory(user=creator)
        plan = RetainerPlanFactory(creator=profile, name="Basic")
        RetainerPlanFactory(creator=profile, name="Hidden", is_active=False)
        user = ClientUserFactory()
        client.force_login(user)

        response = client.get(reverse("creator_retainer_plans", kwargs={"creator_id": profile.pk}))

        assert response.status_code == 200
        assert plan in response.context["plans"]
        assert all(p.is_active for p in response.context["plans"])

    def test_anonymous_redirected(self, client):
        profile = CreatorProfileFactory()
        response = client.get(reverse("creator_retainer_plans", kwargs={"creator_id": profile.pk}))
        assert response.status_code == 302


@pytest.mark.django_db
class TestSubscribeRetainer:
    def test_non_client_cannot_subscribe(self, client):
        creator = CreatorUserFactory()
        profile = CreatorProfileFactory(user=creator)
        plan = RetainerPlanFactory(creator=profile)
        client.force_login(creator)

        response = client.get(reverse("subscribe_retainer", kwargs={"plan_id": plan.pk}))

        assert response.status_code == 302
        assert response.url == reverse("home")

    @patch("payments.providers.mpesa.MpesaService")
    def test_client_subscribe_creates_subscription(self, mock_mpesa_cls, client):
        mock_mpesa = MagicMock()
        mock_mpesa.stk_push.return_value = {
            "ResponseCode": "0",
            "CheckoutRequestID": "ws_CO_123",
        }
        mock_mpesa_cls.return_value = mock_mpesa

        profile = CreatorProfileFactory()
        plan = RetainerPlanFactory(creator=profile, monthly_rate=Decimal("2500.00"))
        user = ClientUserFactory()
        client.force_login(user)

        response = client.post(
            reverse("subscribe_retainer", kwargs={"plan_id": plan.pk}),
            data={"phone_number": "0712345678"},
        )

        assert response.status_code == 302
        assert response.url == reverse("my_retainers")
        sub = RetainerSubscription.objects.get(client=user, plan=plan)
        assert sub.status == RetainerSubscription.Status.ACTIVE
        assert sub.payment_reference == "ws_CO_123"
        mock_mpesa.stk_push.assert_called_once()

    def test_duplicate_active_subscription_redirects(self, client):
        profile = CreatorProfileFactory()
        plan = RetainerPlanFactory(creator=profile)
        user = ClientUserFactory()
        RetainerSubscriptionFactory(client=user, plan=plan)
        client.force_login(user)

        response = client.get(reverse("subscribe_retainer", kwargs={"plan_id": plan.pk}))

        assert response.status_code == 302
        assert response.url == reverse("creator_retainer_plans", kwargs={"creator_id": profile.pk})


@pytest.mark.django_db
class TestMyRetainers:
    def test_non_client_redirected_to_dashboard(self, client):
        creator = CreatorUserFactory()
        client.force_login(creator)

        response = client.get(reverse("my_retainers"))

        assert response.status_code == 302
        assert response.url == reverse("dashboard")

    def test_auto_expires_stale_subscriptions(self, client):
        user = ClientUserFactory()
        plan = RetainerPlanFactory()
        stale = RetainerSubscriptionFactory(
            client=user,
            plan=plan,
            expires_at=timezone.now() - timedelta(days=1),
        )
        client.force_login(user)

        response = client.get(reverse("my_retainers"))

        assert response.status_code == 200
        stale.refresh_from_db()
        assert stale.status == RetainerSubscription.Status.EXPIRED


@pytest.mark.django_db
class TestManageRetainerPlans:
    def test_creator_can_create_plan(self, client):
        creator = CreatorUserFactory()
        CreatorProfileFactory(user=creator)
        client.force_login(creator)

        response = client.post(
            reverse("manage_retainer_plans"),
            data={
                "action": "create",
                "name": "Pro",
                "monthly_rate": "5000",
                "included_hours": "3",
                "description": "Priority support",
                "features": "Chat,Calls",
            },
        )

        assert response.status_code == 200
        assert RetainerPlan.objects.filter(creator__user=creator, name="Pro").exists()

    def test_client_cannot_manage_plans(self, client):
        client.force_login(ClientUserFactory())

        response = client.get(reverse("manage_retainer_plans"))

        assert response.status_code == 302
        assert response.url == reverse("dashboard")


@pytest.mark.django_db
class TestExpireRetainerTask:
    def test_expire_retainer_subscriptions_marks_stale(self):
        active = RetainerSubscriptionFactory(
            expires_at=timezone.now() + timedelta(days=5),
        )
        stale = RetainerSubscriptionFactory(
            expires_at=timezone.now() - timedelta(hours=1),
        )

        result = expire_retainer_subscriptions()

        active.refresh_from_db()
        stale.refresh_from_db()
        assert active.status == RetainerSubscription.Status.ACTIVE
        assert stale.status == RetainerSubscription.Status.EXPIRED
        assert "Expired 1" in result
