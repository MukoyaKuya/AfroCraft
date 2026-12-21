"""
Shared test fixtures for Ujuzi.Space.

Usage::
    pytest . -x --reuse-db  # fast incremental runs
"""
import pytest

# Call get_user_model() lazily or inside fixtures/type hinting to avoid ImproperlyConfigured at import time.


@pytest.fixture
def client_user(db):
    from django.contrib.auth import get_user_model
    User = get_user_model()
    return User.objects.create_user(
        username="test_client",
        email="client@example.com",
        password="StrongPass123!",
        role=User.Role.CLIENT,
        is_email_verified=True,
    )


@pytest.fixture
def creator_user(db):
    from django.contrib.auth import get_user_model
    User = get_user_model()
    return User.objects.create_user(
        username="test_creator",
        email="creator@example.com",
        password="StrongPass123!",
        role=User.Role.CREATOR,
        is_email_verified=True,
    )


@pytest.fixture
def creator_profile(creator_user):
    from profiles.models import CreatorProfile
    return CreatorProfile.objects.create(
        user=creator_user,
        city=CreatorProfile.County.NAIROBI,
        skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
        is_verified=True,
    )


@pytest.fixture
def admin_user(db):
    from django.contrib.auth import get_user_model
    User = get_user_model()
    return User.objects.create_superuser(
        username="test_admin",
        email="admin@example.com",
        password="StrongPass123!",
    )

