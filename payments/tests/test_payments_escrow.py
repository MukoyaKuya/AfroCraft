from decimal import Decimal

from django.test import TestCase, override_settings
from django.urls import reverse

from community.models import Notification
from jobs.models import Job, JobMilestone
from payments.models import Wallet, WalletTransaction
from profiles.models import CreatorProfile
from users.models import User


class PaymentsEscrowViewTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(
            username="escrow_client",
            email="escrow-client@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.creator_user = User.objects.create_user(
            username="escrow_creator",
            email="escrow-creator@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        CreatorProfile.objects.create(
            user=self.creator_user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.BUSINESS_CONSULTING,
        )
        self.job = Job.objects.create(
            client=self.client_user,
            assigned_to=self.creator_user,
            title="Escrow contract review",
            description="Review agreement.",
            job_type=Job.JobType.CONTENT_WRITING,
            skill_category=CreatorProfile.Skill.BUSINESS_CONSULTING,
            county=CreatorProfile.County.NAIROBI,
            status=Job.Status.IN_PROGRESS,
        )

    def test_client_can_create_job_milestone(self):
        self.client.force_login(self.client_user)

        response = self.client.post(
            reverse("job_milestones", args=[self.job.pk]),
            {
                "title": "First draft",
                "description": "Prepare the first draft.",
                "amount": "10000.00",
                "due_date": "",
            },
        )

        milestone = JobMilestone.objects.get(job=self.job)
        self.assertRedirects(response, reverse("job_milestones", args=[self.job.pk]))
        self.assertEqual(milestone.title, "First draft")
        self.assertEqual(milestone.amount, Decimal("10000.00"))
        self.assertEqual(milestone.status, JobMilestone.Status.PENDING)

    def test_assigned_creator_can_request_release_for_funded_milestone(self):
        milestone = self.create_milestone(status=JobMilestone.Status.FUNDED)
        self.client.force_login(self.creator_user)

        response = self.client.post(reverse("request_release", args=[milestone.pk]))

        milestone.refresh_from_db()
        self.assertRedirects(response, reverse("job_milestones", args=[self.job.pk]))
        self.assertEqual(milestone.status, JobMilestone.Status.SUBMITTED)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.client_user,
                title="Work Submitted for Review",
                link=f"/jobs/{self.job.pk}/milestones/",
            ).exists()
        )

    @override_settings(PLATFORM_COMMISSION_RATE=0.07)
    def test_client_can_release_funded_milestone_to_creator_wallet(self):
        milestone = self.create_milestone(status=JobMilestone.Status.FUNDED)
        self.client.force_login(self.client_user)

        response = self.client.post(reverse("release_funds", args=[milestone.pk]))

        milestone.refresh_from_db()
        wallet = Wallet.objects.get(user=self.creator_user)
        self.assertRedirects(response, reverse("job_milestones", args=[self.job.pk]))
        self.assertEqual(milestone.status, JobMilestone.Status.RELEASED)
        self.assertEqual(wallet.balance, Decimal("9300.00"))
        self.assertTrue(
            WalletTransaction.objects.filter(
                wallet=wallet,
                amount=Decimal("9300.00"),
                transaction_type=WalletTransaction.TransactionType.EARNING,
            ).exists()
        )
        self.assertTrue(Notification.objects.filter(recipient=self.creator_user, title="Funds Released!").exists())

    def test_wallet_view_is_restricted_to_professionals(self):
        self.client.force_login(self.client_user)
        client_response = self.client.get(reverse("wallet"))

        self.client.force_login(self.creator_user)
        creator_response = self.client.get(reverse("wallet"))

        self.assertRedirects(client_response, reverse("dashboard"))
        self.assertEqual(creator_response.status_code, 200)
        self.assertTrue(Wallet.objects.filter(user=self.creator_user).exists())

    def create_milestone(self, *, status):
        return JobMilestone.objects.create(
            job=self.job,
            title="Review draft",
            description="Review the first draft.",
            amount=Decimal("10000.00"),
            status=status,
        )
