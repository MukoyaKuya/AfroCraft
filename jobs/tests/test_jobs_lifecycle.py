from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from community.models import Notification
from jobs.models import Job, JobProposal, JobReview
from profiles.models import CreatorProfile
from security.models import AuditLog
from users.models import User


class JobLifecycleFlowTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(
            username="lifecycle_client",
            email="lifecycle-client@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.creator_user = User.objects.create_user(
            username="lifecycle_creator",
            email="lifecycle-creator@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        self.creator_profile = CreatorProfile.objects.create(
            user=self.creator_user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.BUSINESS_CONSULTING,
        )

    def test_client_can_post_job_with_notification_and_audit_event(self):
        self.client.force_login(self.client_user)

        response = self.client.post(reverse("post_job"), self.job_payload())

        job = Job.objects.get(title="Review distribution agreement")
        self.assertRedirects(response, reverse("job_detail", args=[job.pk]))
        self.assertTrue(Notification.objects.filter(recipient=self.creator_user, link=f"/jobs/{job.pk}/").exists())
        self.assert_audit_event("job_created", "Job", job.pk)

    def test_client_post_notifies_professionals_who_can_see_the_job_board(self):
        other_creator = User.objects.create_user(
            username="lifecycle_other_creator",
            email="lifecycle-other-creator@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        CreatorProfile.objects.create(
            user=other_creator,
            city=CreatorProfile.County.MOMBASA,
            skill_category=CreatorProfile.Skill.AUDIO_MUSIC,
        )
        second_creator = User.objects.create_user(
            username="lifecycle_second_creator",
            email="lifecycle-second-creator@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        CreatorProfile.objects.create(
            user=second_creator,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.DIGITAL_MARKETING,
        )
        self.client.force_login(self.client_user)

        response = self.client.post(reverse("post_job"), self.job_payload())

        job = Job.objects.get(title="Review distribution agreement")
        self.assertRedirects(response, reverse("job_detail", args=[job.pk]))
        self.assertTrue(Notification.objects.filter(recipient=other_creator, link=f"/jobs/{job.pk}/").exists())
        self.assertTrue(Notification.objects.filter(recipient=second_creator, link=f"/jobs/{job.pk}/").exists())

    def test_client_can_edit_open_job(self):
        job = self.create_job()
        self.client.force_login(self.client_user)

        response = self.client.post(
            reverse("edit_job", args=[job.pk]),
            self.job_payload(title="Updated distribution agreement", budget_max="22000.00"),
        )

        job.refresh_from_db()
        self.assertRedirects(response, reverse("job_detail", args=[job.pk]))
        self.assertEqual(job.title, "Updated distribution agreement")
        self.assertEqual(job.budget_max, Decimal("22000.00"))
        self.assert_audit_event("job_updated", "Job", job.pk)

    def test_client_can_cancel_open_job_and_notify_proposer(self):
        job = self.create_job()
        self.create_proposal(job)
        self.client.force_login(self.client_user)

        response = self.client.post(reverse("cancel_job", args=[job.pk]))

        job.refresh_from_db()
        self.assertRedirects(response, reverse("jobs_list"))
        self.assertEqual(job.status, Job.Status.CANCELLED)
        self.assertTrue(Notification.objects.filter(recipient=self.creator_user, link=f"/jobs/{job.pk}/").exists())
        self.assert_audit_event("job_cancelled", "Job", job.pk)

    @patch("jobs.services.send_group_event")
    def test_cancel_job_broadcasts_job_removed_event(self, send_group_event_mock):
        job = self.create_job()
        self.client.force_login(self.client_user)

        response = self.client.post(reverse("cancel_job", args=[job.pk]))

        job.refresh_from_db()
        self.assertRedirects(response, reverse("jobs_list"))
        self.assertEqual(job.status, Job.Status.CANCELLED)
        send_group_event_mock.assert_called_once()
        event = send_group_event_mock.call_args.kwargs["event"]
        self.assertEqual(event["type"], "job.removed")
        self.assertEqual(event["job_id"], job.pk)
        self.assertEqual(event["status"], Job.Status.CANCELLED)

    def test_client_can_complete_job_and_review_professional(self):
        job = self.create_job(status=Job.Status.IN_PROGRESS, assigned_to=self.creator_user)
        self.client.force_login(self.client_user)

        complete_response = self.client.post(reverse("complete_job", args=[job.pk]))
        job.refresh_from_db()

        self.assertRedirects(complete_response, reverse("review_job", args=[job.pk]))
        self.assertEqual(job.status, Job.Status.COMPLETED)
        self.assertTrue(Notification.objects.filter(recipient=self.creator_user, link=f"/jobs/{job.pk}/").exists())
        self.assert_audit_event("job_completed", "Job", job.pk)

        review_response = self.client.post(
            reverse("review_job", args=[job.pk]),
            {"rating": "5", "comment": "Excellent work."},
        )

        review = JobReview.objects.get(job=job)
        self.assertRedirects(review_response, reverse("job_detail", args=[job.pk]))
        self.assertEqual(review.rating, 5)
        self.assert_audit_event("job_reviewed", "JobReview", review.pk)

    def create_job(self, *, status=Job.Status.OPEN, assigned_to=None):
        return Job.objects.create(
            client=self.client_user,
            title="Review distribution agreement",
            description="Need a distribution agreement reviewed.",
            job_type=Job.JobType.CONTENT_WRITING,
            skill_category=CreatorProfile.Skill.BUSINESS_CONSULTING,
            county=CreatorProfile.County.NAIROBI,
            budget_type=Job.BudgetType.FIXED,
            budget_min=Decimal("10000.00"),
            budget_max=Decimal("18000.00"),
            status=status,
            assigned_to=assigned_to,
        )

    def create_proposal(self, job):
        return JobProposal.objects.create(
            job=job,
            professional=self.creator_user,
            cover_letter="I can assist.",
            proposed_rate=Decimal("12000.00"),
            rate_type=Job.BudgetType.FIXED,
            estimated_duration="1 week",
        )

    def job_payload(self, *, title="Review distribution agreement", budget_max="18000.00"):
        return {
            "title": title,
            "description": "Need a distribution agreement reviewed.",
            "job_type": Job.JobType.CONTENT_WRITING,
            "skill_category": CreatorProfile.Skill.BUSINESS_CONSULTING,
            "county": CreatorProfile.County.NAIROBI,
            "budget_type": Job.BudgetType.FIXED,
            "budget_min": "10000.00",
            "budget_max": budget_max,
            "deadline": "",
            "urgency": "on",
        }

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
