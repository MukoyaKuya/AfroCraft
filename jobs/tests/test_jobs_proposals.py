from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from community.models import Notification
from jobs.models import Job, JobProposal
from profiles.models import CreatorProfile
from security.models import AuditLog
from users.models import User
from workrooms.models import WorkRoom


class JobProposalFlowTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(
            username="proposal_client",
            email="proposal-client@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.creator_user = User.objects.create_user(
            username="proposal_creator",
            email="proposal-creator@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        self.other_creator = User.objects.create_user(
            username="proposal_other_creator",
            email="proposal-other-creator@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        self.job = Job.objects.create(
            client=self.client_user,
            title="Review supplier contract",
            description="Need a contract review.",
            job_type=Job.JobType.CONTENT_WRITING,
            skill_category=CreatorProfile.Skill.BUSINESS_CONSULTING,
            county=CreatorProfile.County.NAIROBI,
            status=Job.Status.OPEN,
        )

    @patch("jobs.services.EmailService.send_proposal_received")
    def test_submit_proposal_creates_notification_and_audit_event(self, send_email):
        self.client.force_login(self.creator_user)

        response = self.client.post(
            reverse("submit_proposal", args=[self.job.pk]),
            {
                "cover_letter": "I can help with this contract.",
                "proposed_rate": "15000.00",
                "rate_type": Job.BudgetType.FIXED,
                "estimated_duration": "3 days",
            },
        )

        proposal = JobProposal.objects.get(job=self.job, professional=self.creator_user)
        self.assertRedirects(response, reverse("job_detail", args=[self.job.pk]))
        self.assertEqual(proposal.status, JobProposal.Status.PENDING)
        self.assertTrue(Notification.objects.filter(recipient=self.client_user, link=f"/jobs/{self.job.pk}/").exists())
        self.assert_audit_event("proposal_submitted", "JobProposal", proposal.pk)
        send_email.assert_called_once_with(proposal)

    @patch("jobs.services.EmailService.send_proposal_rejected")
    def test_client_can_reject_proposal_through_jobs_service(self, send_email):
        proposal = self.create_proposal(self.creator_user)
        self.client.force_login(self.client_user)

        response = self.client.post(reverse("manage_proposal", args=[proposal.pk, "reject"]))

        proposal.refresh_from_db()
        self.assertRedirects(response, reverse("job_detail", args=[self.job.pk]))
        self.assertEqual(proposal.status, JobProposal.Status.REJECTED)
        self.assert_audit_event("proposal_rejected", "JobProposal", proposal.pk)
        send_email.assert_called_once_with(proposal)

    @patch("jobs.services.EmailService.send_proposal_accepted")
    def test_accept_proposal_opens_workroom(self, send_email):
        proposal = self.create_proposal(self.creator_user)
        self.client.force_login(self.client_user)

        response = self.client.post(reverse("manage_proposal", args=[proposal.pk, "accept"]))

        proposal.refresh_from_db()
        self.job.refresh_from_db()
        self.assertRedirects(response, reverse("job_detail", args=[self.job.pk]))
        self.assertEqual(proposal.status, JobProposal.Status.ACCEPTED)
        self.assertEqual(self.job.status, Job.Status.IN_PROGRESS)
        self.assertEqual(self.job.assigned_to_id, self.creator_user.id)

        room = WorkRoom.objects.get(job=self.job, status=WorkRoom.Status.ACTIVE)
        self.assertEqual(room.client_id, self.client_user.id)
        self.assertEqual(room.creator_id, self.creator_user.id)
        send_email.assert_called_once_with(proposal)

        # Idempotent if accept path somehow re-enters ensure
        from workrooms.services import ensure_workroom_for_job

        again = ensure_workroom_for_job(self.job)
        self.assertEqual(again.pk, room.pk)

    @patch("jobs.services.EmailService.send_proposal_accepted")
    def test_job_detail_shows_workroom_link_after_accept(self, send_email):
        proposal = self.create_proposal(self.creator_user)
        self.client.force_login(self.client_user)

        self.client.post(reverse("manage_proposal", args=[proposal.pk, "accept"]))

        room = WorkRoom.objects.get(job=self.job)
        room_url = reverse("workroom_detail", args=[room.pk])

        detail = self.client.get(reverse("job_detail", args=[self.job.pk]))
        self.assertContains(detail, "Open workroom")
        self.assertContains(detail, room_url)

        self.client.force_login(self.creator_user)
        creator_detail = self.client.get(reverse("job_detail", args=[self.job.pk]))
        self.assertContains(creator_detail, "Open workroom")
        self.assertContains(creator_detail, room_url)

    @patch("jobs.services.EmailService.send_proposal_shortlisted")
    def test_client_can_shortlist_proposal_through_jobs_service(self, send_email):
        proposal = self.create_proposal(self.creator_user)
        self.client.force_login(self.client_user)

        response = self.client.post(reverse("manage_proposal", args=[proposal.pk, "shortlist"]))

        proposal.refresh_from_db()
        self.assertRedirects(response, reverse("job_detail", args=[self.job.pk]))
        self.assertEqual(proposal.status, JobProposal.Status.SHORTLISTED)
        self.assert_audit_event("proposal_shortlisted", "JobProposal", proposal.pk)
        send_email.assert_called_once_with(proposal)

    def test_professional_can_withdraw_own_pending_proposal(self):
        proposal = self.create_proposal(self.creator_user)
        self.client.force_login(self.creator_user)

        response = self.client.post(reverse("withdraw_proposal", args=[proposal.pk]))

        proposal.refresh_from_db()
        self.assertRedirects(response, reverse("my_proposals"))
        self.assertEqual(proposal.status, JobProposal.Status.WITHDRAWN)
        self.assertTrue(Notification.objects.filter(recipient=self.client_user, link=f"/jobs/{self.job.pk}/").exists())
        self.assert_audit_event("proposal_withdrawn", "JobProposal", proposal.pk)

    def create_proposal(self, professional):
        return JobProposal.objects.create(
            job=self.job,
            professional=professional,
            cover_letter="I can assist.",
            proposed_rate=Decimal("12000.00"),
            rate_type=Job.BudgetType.FIXED,
            estimated_duration="1 week",
        )

    def assert_audit_event(self, event_type, resource_type, resource_id):
        self.assertTrue(
            AuditLog.objects.filter(
                action="security_event",
                resource_type=resource_type,
                resource_id=str(resource_id),
                details__event_type=event_type,
            ).exists(),
            f"Missing audit event {event_type} for {resource_type} {resource_id}",
        )
