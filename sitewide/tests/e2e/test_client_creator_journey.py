"""
Automated E2E browser tests covering multi-user client hiring, escrow funding simulation, and creator payout workflows.
"""

import time
from decimal import Decimal

from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from bookings.models import Appointment
from payments.models import Payment, Payout
from profiles.models import CreatorProfile
from sitewide.tests.e2e.base import PlaywrightTestCase
from users.models import User


@override_settings(
    PLATFORM_COMMISSION_RATE=0.07,
    MIN_PAYOUT_AMOUNT=50,
    DEBUG=True,  # Enable simulate callback route
)
class ClientCreatorJourneyE2ETests(PlaywrightTestCase):
    """
    E2E browser tests for multi-user legal marketplace interactions.
    """
    def setUp(self):
        super().setUp()
        self.client_user = User.objects.create_user(
            username="client_e2e_browser",
            email="client-browser@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.creator_user = User.objects.create_user(
            username="creator_e2e_browser",
            email="creator-browser@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        self.profile = CreatorProfile.objects.create(
            user=self.creator_user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.BUSINESS_CONSULTING,
            phone="0712345678",
            bio="Experienced Corporate Creator ready to assist.",
        )

    def test_01_client_marketplace_and_profile_view(self):
        """
        Test Flow 1: Client logs in, navigates to creator directory, and views creator profile detail.
        """
        self.login_client(self.client_user.username, "StrongPass123!")

        # Navigate to creator directory
        self.page.goto(f"{self.live_server_url}{reverse('creators_directory')}")
        self.page.wait_for_load_state('networkidle')
        
        # Verify creator appears in search / directory or navigate to detail directly
        detail_url = f"{self.live_server_url}{reverse('creator_detail', args=[self.profile.id])}"
        self.page.goto(detail_url)
        self.page.wait_for_load_state('networkidle')

        # Verify page content contains creator bio or name
        content = self.page.content()
        self.assertIn("Experienced Corporate Creator", content)

    def test_02_escrow_funding_simulation_journey(self):
        """
        Test Flow 2: Simulate M-Pesa escrow funding via developer webhook simulation UI.
        """
        # Create an appointment and pending payment
        appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.profile,
            date=timezone.now().date(),
            time="10:00:00",
            status=Appointment.Status.PENDING,
        )
        payment = Payment.objects.create(
            appointment=appointment,
            amount=Decimal("1000.00"),
            phone_number="0712345678",
            transaction_code="WS_CO_E2E_TEST_12345",
            checkout_request_id="ws_CO_E2E_TEST_12345",
            status=Payment.Status.PENDING,
        )

        self.login_client(self.client_user.username, "StrongPass123!")

        # Navigate to developer simulation tool
        self.page.goto(f"{self.live_server_url}{reverse('simulate_callback')}")
        self.page.wait_for_load_state('networkidle')

        # Click Simulate Success button
        self.submit_and_wait('button[name="action"][value="success"]')

        # Verify payment status changed in database
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.COMPLETED)

    def test_03_creator_earnings_and_hardened_payout(self):
        """
        Test Flow 3: Creator logs in, checks earnings balance, and tests Phase 3 payout security checks.
        """
        # Create completed appointment payment for KES 10,000 (net earnings = 9300.00)
        appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.profile,
            date=timezone.now().date(),
            time="14:00:00",
            status=Appointment.Status.COMPLETED,
        )
        Payment.objects.create(
            appointment=appointment,
            amount=Decimal("10000.00"),
            phone_number="0712345678",
            transaction_code="WS_CO_E2E_EARN_99999",
            status=Payment.Status.COMPLETED,
        )

        self.login_creator(self.creator_user.username, "StrongPass123!")

        # 1. Test successful withdrawal initiation immediately after fresh login
        self.page.goto(f"{self.live_server_url}{reverse('creator_earnings')}")
        self.page.wait_for_load_state('networkidle')

        # Click Request Withdrawal
        self.submit_and_wait('form[action*="payout"] button')

        # Verify Payout record was created
        self.assertEqual(Payout.objects.filter(creator=self.profile).count(), 1)
        payout = Payout.objects.get(creator=self.profile)
        self.assertEqual(payout.amount, Decimal("9300.00"))

        # 2. Test Phase 3 Security Hardening (M-Pesa Redirection Protection)
        # Sleep 1s to ensure updated_at is strictly greater than last_login
        time.sleep(1)
        self.profile.phone = "0799999999"
        self.profile.save()

        # Add more earnings so balance > 0 for the second withdrawal attempt
        appointment2 = Appointment.objects.create(
            client=self.client_user,
            creator=self.profile,
            date=timezone.now().date(),
            time="15:00:00",
            status=Appointment.Status.COMPLETED,
        )
        Payment.objects.create(
            appointment=appointment2,
            amount=Decimal("5000.00"),
            phone_number="0712345678",
            transaction_code="WS_CO_E2E_EARN_88888",
            status=Payment.Status.COMPLETED,
        )

        # Try to request withdrawal again
        self.page.goto(f"{self.live_server_url}{reverse('creator_earnings')}")
        self.page.wait_for_load_state('networkidle')
        self.submit_and_wait('form[action*="payout"] button')

        # Verify second payout was NOT created due to security block
        self.assertEqual(Payout.objects.filter(creator=self.profile).count(), 1)
        content = self.page.content()
        self.assertIn("Your profile details were recently updated", content)
