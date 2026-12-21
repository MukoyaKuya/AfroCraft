"""
End-to-end integration tests for job escrow milestone lifecycle & creator payout workflows.
Covers:
- Creating a job milestone by client
- Funding milestone via simulated M-Pesa STK push and callback confirmation
- Work submission by assigned creator and client review notification
- Releasing funds by client with 7% platform fee deduction & wallet credit
- Requesting withdrawal / payout by creator from accumulated wallet earnings
"""

from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from community.models import Notification
from jobs.models import JobMilestone, Job
from payments.models import Payout, Wallet, WalletTransaction
from payments.services import EscrowService
from profiles.models import CreatorProfile
from users.models import User


@override_settings(
    PLATFORM_COMMISSION_RATE=0.07,
    MIN_PAYOUT_AMOUNT=50,
)
class EscrowMilestoneIntegrationTests(TestCase):
    """
    Full end-to-end integration test suite for escrow milestone funding, release, and payout.
    """

    def setUp(self):
        self.client_user = User.objects.create_user(
            username="escrow_client_e2e",
            email="client-e2e@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.creator_user = User.objects.create_user(
            username="escrow_creator_e2e",
            email="creator-e2e@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        self.profile = CreatorProfile.objects.create(
            user=self.creator_user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.BUSINESS_CONSULTING,
            phone="0712345678",
        )
        self.job = Job.objects.create(
            client=self.client_user,
            assigned_to=self.creator_user,
            title="Comprehensive Corporate Restructuring",
            description="End-to-end legal support and document drafting.",
            job_type=Job.JobType.CONTENT_WRITING,
            skill_category=CreatorProfile.Skill.BUSINESS_CONSULTING,
            county=CreatorProfile.County.NAIROBI,
            status=Job.Status.IN_PROGRESS,
        )

    @patch("payments.providers.mpesa.MpesaService")
    def test_escrow_milestone_lifecycle_and_payout(self, mock_mpesa_cls):
        """
        Executes the full escrow milestone lifecycle: create -> fund -> submit work -> release funds -> request payout.
        """
        # ── Step 1: Client creates a job milestone ────────────────────────────
        self.client.force_login(self.client_user)
        milestones_url = reverse("job_milestones", args=[self.job.pk])

        response = self.client.post(
            milestones_url,
            {
                "title": "Phase 1: Due Diligence & Draft",
                "description": "Complete corporate due diligence report and initial drafts.",
                "amount": "10000.00",
                "due_date": "",
            },
        )

        self.assertRedirects(response, milestones_url)
        self.assertEqual(JobMilestone.objects.filter(job=self.job).count(), 1)
        milestone = JobMilestone.objects.get(job=self.job)
        self.assertEqual(milestone.title, "Phase 1: Due Diligence & Draft")
        self.assertEqual(milestone.amount, Decimal("10000.00"))
        self.assertEqual(milestone.status, JobMilestone.Status.PENDING)

        # ── Step 2: Client funds milestone via M-Pesa STK Push ────────────────
        mock_instance = mock_mpesa_cls.return_value
        mock_instance.stk_push.return_value = {"ResponseCode": "0", "CheckoutRequestID": "ws_CO_ESCROW_123"}

        fund_url = reverse("fund_milestone", args=[milestone.pk])
        response = self.client.post(fund_url, {"phone_number": "0712345678"}, follow=True)

        self.assertEqual(response.status_code, 200)
        # Verify STK push was triggered
        mock_instance.stk_push.assert_called_once_with("254712345678", Decimal("10000.00"))

        # Simulate M-Pesa webhook / reconciliation confirming receipt of funds
        EscrowService.fund_milestone(milestone, "MPESA_RCPT_ESCROW_001")
        milestone.refresh_from_db()
        self.assertEqual(milestone.status, JobMilestone.Status.FUNDED)

        # ── Step 3: Creator submits completed work for review ────────────────
        self.client.force_login(self.creator_user)
        submit_url = reverse("request_release", args=[milestone.pk])
        response = self.client.post(submit_url, {})

        self.assertRedirects(response, milestones_url)
        milestone.refresh_from_db()
        self.assertEqual(milestone.status, JobMilestone.Status.SUBMITTED)

        # Verify client received notification
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.client_user,
                title="Work Submitted for Review",
                link=f"/jobs/{self.job.pk}/milestones/",
            ).exists()
        )

        # ── Step 4: Client reviews and releases funds (net of 7% fee) ─────────
        self.client.force_login(self.client_user)
        release_url = reverse("release_funds", args=[milestone.pk])
        response = self.client.post(release_url, {})

        self.assertRedirects(response, milestones_url)
        milestone.refresh_from_db()
        self.assertEqual(milestone.status, JobMilestone.Status.RELEASED)

        # Verify creator wallet balance is credited net amount (10000 - 7% = 9300.00)
        wallet = Wallet.objects.get(user=self.creator_user)
        self.assertEqual(wallet.balance, Decimal("9300.00"))

        # Verify WalletTransaction record created
        self.assertTrue(
            WalletTransaction.objects.filter(
                wallet=wallet,
                amount=Decimal("9300.00"),
                transaction_type=WalletTransaction.TransactionType.EARNING,
            ).exists()
        )

        # Verify creator received notification
        self.assertTrue(Notification.objects.filter(recipient=self.creator_user, title="Funds Released!").exists())

        # ── Step 5: Creator requests withdrawal / payout from accumulated balance
        self.client.force_login(self.creator_user)
        payout_url = reverse("request_payout")
        response = self.client.post(payout_url, {})

        self.assertRedirects(response, reverse("creator_earnings"))

        # Verify Payout record was created for the full balance
        self.assertEqual(Payout.objects.filter(creator=self.profile).count(), 1)
        payout = Payout.objects.get(creator=self.profile)
        self.assertEqual(payout.amount, Decimal("9300.00"))
        self.assertEqual(payout.mpesa_number, "0712345678")
        self.assertEqual(payout.status, Payout.Status.PENDING)
