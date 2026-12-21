"""Shared factory-boy factories for Ujuzi.Space tests."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import factory
from django.contrib.auth import get_user_model
from django.utils import timezone
from factory.django import DjangoModelFactory

from payments.models import Payout
from profiles.models import County, Agency, CreatorProfile
from retainers.models import RetainerPlan, RetainerSubscription
from security.models import UserReport

User = get_user_model()

DEFAULT_PASSWORD = "StrongPass123!"


class UserFactory(DjangoModelFactory):
    class Meta:
        model = User
        skip_postgeneration_save = True

    username = factory.Sequence(lambda n: f"user_{n}")
    email = factory.LazyAttribute(lambda obj: f"{obj.username}@example.com")
    first_name = factory.Faker("first_name")
    last_name = factory.Faker("last_name")
    role = User.Role.CLIENT
    is_email_verified = True
    is_active = True

    @factory.post_generation
    def password(self, create, extracted, **kwargs):
        raw = extracted if extracted is not None else DEFAULT_PASSWORD
        self.set_password(raw)
        if create:
            self.save(update_fields=["password"])


class ClientUserFactory(UserFactory):
    role = User.Role.CLIENT
    username = factory.Sequence(lambda n: f"client_{n}")


class CreatorUserFactory(UserFactory):
    role = User.Role.CREATOR
    username = factory.Sequence(lambda n: f"creator_{n}")


class AdminUserFactory(UserFactory):
    username = factory.Sequence(lambda n: f"admin_{n}")
    email = factory.LazyAttribute(lambda obj: f"{obj.username}@example.com")
    is_staff = True
    is_superuser = True
    role = User.Role.CLIENT


class CreatorProfileFactory(DjangoModelFactory):
    class Meta:
        model = CreatorProfile

    user = factory.SubFactory(CreatorUserFactory)
    city = County.NAIROBI
    skill_category = CreatorProfile.Skill.GRAPHIC_DESIGN
    is_verified = True
    bio = "Experienced creator."
    phone = "+254700000000"


class AgencyFactory(DjangoModelFactory):
    class Meta:
        model = Agency

    name = factory.Sequence(lambda n: f"Agency {n}")
    location = County.NAIROBI
    is_verified = False
    description = "A agency under review."


class PayoutFactory(DjangoModelFactory):
    class Meta:
        model = Payout

    creator = factory.SubFactory(CreatorProfileFactory)
    amount = "1500.00"
    mpesa_number = "254712345678"
    status = Payout.Status.PENDING


class RetainerPlanFactory(DjangoModelFactory):
    class Meta:
        model = RetainerPlan

    creator = factory.SubFactory(CreatorProfileFactory)
    name = factory.Sequence(lambda n: f"Plan {n}")
    description = "Monthly retainer access."
    monthly_rate = Decimal("3000.00")
    included_hours = 2
    features = "Priority booking,Direct chat"
    is_active = True


class RetainerSubscriptionFactory(DjangoModelFactory):
    class Meta:
        model = RetainerSubscription

    client = factory.SubFactory(ClientUserFactory)
    plan = factory.SubFactory(RetainerPlanFactory)
    status = RetainerSubscription.Status.ACTIVE
    expires_at = factory.LazyFunction(lambda: timezone.now() + timedelta(days=30))
    payment_reference = factory.Sequence(lambda n: f"RET-{n}")
    amount_paid = Decimal("3000.00")


class UserReportFactory(DjangoModelFactory):
    class Meta:
        model = UserReport

    reporter = factory.SubFactory(ClientUserFactory)
    reported_user = factory.SubFactory(CreatorUserFactory)
    category = UserReport.Category.OTHER
    description = "Automated factory report for tests."
    status = UserReport.Status.PENDING
