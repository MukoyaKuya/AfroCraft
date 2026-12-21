import os

import django

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

import random

from django.contrib.auth import get_user_model
from django.utils import timezone

from bookings.models import Appointment
from jobs.models import Job, JobReview
from profiles.models import CreatorProfile, Review

User = get_user_model()

def run_test():
    print("--- Starting Rating System Test ---")

    # 1. Create unique test users
    suffix = str(random.randint(1000, 9999))

    # Client
    client_email = f"test_client_{suffix}@example.com"
    client, created = User.objects.get_or_create(username=f"client_{suffix}", email=client_email, role='CLIENT')
    if created:
        client.set_password(os.getenv('TEST_USER_PASSWORD', 'password123'))
        client.save()
        print(f"Created Client: {client.username}")

    # Creator
    adv_email = f"test_creator_{suffix}@example.com"
    creator_user, created = User.objects.get_or_create(username=f"adv_{suffix}", email=adv_email, role='CREATOR')
    if created:
        creator_user.set_password(os.getenv('TEST_USER_PASSWORD', 'password123'))
        creator_user.save()
        print(f"Created Creator User: {creator_user.username}")

    # Creator Profile
    profile, created = CreatorProfile.objects.get_or_create(
        user=creator_user,
        defaults={
            'rating': 2.0,
            'years_of_experience': 5,
            'hourly_rate': 1000
        }
    )
    if created:
        print("Created Creator Profile")
    else:
        # Reset for test
        profile.rating = 2.0
        profile.review_count = 0
        profile.save()
        print("Reset Creator Profile rating to 2.0")

    print(f"Initial Rating: {profile.rating} ({profile.review_count} reviews)")

    # ---------------------------------------------------------
    # TEST 1: Appointment Review
    # ---------------------------------------------------------
    print("\n[Step 1] Testing Appointment Review (5 Stars)...")

    appointment = Appointment.objects.create(
        client=client,
        creator=profile,
        date=timezone.now().date(),
        time=timezone.now().time(),
        status=Appointment.Status.COMPLETED # Must be completed to review
    )

    # Reviewing
    Review.objects.create(
        appointment=appointment,
        rating=5,
        comment="Excellent service!"
    )

    # Trigger calculation manually as it's usually done in the view
    profile.recalculate_rating()
    profile.refresh_from_db()

    print(f"New Rating after 5* review: {profile.rating} (Expected ~5.0 or high 4.x due to boosts)")
    print(f"Review Count: {profile.review_count}")

    # ---------------------------------------------------------
    # TEST 2: Job Review
    # ---------------------------------------------------------
    print("\n[Step 2] Testing Job Review (1 Star)...")

    job = Job.objects.create(
        client=client,
        title=f"Test Job {suffix}",
        description="Test description",
        job_type=Job.JobType.CONTENT_WRITING,
        skill_category=CreatorProfile.Skill.COMMERCIAL,
        county=CreatorProfile.County.NAIROBI,
        assigned_to=creator_user,
        status=Job.Status.COMPLETED
    )

    JobReview.objects.create(
        job=job,
        rating=1,
        comment="Terrible work."
    )

    # Trigger calculation
    profile.recalculate_rating()
    profile.refresh_from_db()

    print(f"New Rating after 1* job review: {profile.rating} (Expected ~3.0)")
    print(f"Review Count: {profile.review_count}")

    # ---------------------------------------------------------
    # TEST 3: Boost Mechanic Verification
    # ---------------------------------------------------------
    # Base calculation is usually just average: (5 + 1) / 2 = 3.0.
    # But `recalculate_rating` adds boosts for experience, jobs count, win rate.
    # Let's see exactly what we got.

    expected_base = (5 + 1) / 2 # 3.0
    actual = profile.rating

    if actual >= expected_base:
         print(f"\n[SUCCESS] Rating system is working. Actual {actual} >= Base Average {expected_base} (Boosts applied)")
    else:
         print(f"\n[WARNING] Actual rating {actual} is lower than base average {expected_base} (Check logic?)")

    print("\n--- Test Complete ---")

if __name__ == '__main__':
    run_test()
