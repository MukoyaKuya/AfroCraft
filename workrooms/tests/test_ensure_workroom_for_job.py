from django.test import RequestFactory, TestCase

from community.models import Notification
from jobs.models import Job
from profiles.models import CreatorProfile
from users.models import User
from workrooms.models import WorkRoom
from workrooms.services import ensure_workroom_for_job


class EnsureWorkRoomForJobTests(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(
            username="cr_job_client",
            email="cr-job-client@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
            first_name="Lorna",
        )
        self.creator_user = User.objects.create_user(
            username="cr_job_adv",
            email="cr-job-adv@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            is_email_verified=True,
            first_name="Amos",
        )
        CreatorProfile.objects.create(
            user=self.creator_user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.BUSINESS_CONSULTING,
        )
        self.job = Job.objects.create(
            client=self.client_user,
            title="Draft shareholder agreement",
            description="Need corporate counsel.",
            job_type=Job.JobType.CONTENT_WRITING,
            skill_category=CreatorProfile.Skill.BUSINESS_CONSULTING,
            county=CreatorProfile.County.NAIROBI,
            status=Job.Status.IN_PROGRESS,
            assigned_to=self.creator_user,
        )
        self.request = RequestFactory().post("/jobs/")
        self.request.user = self.client_user

    def test_creates_active_room_linked_to_job(self):
        room = ensure_workroom_for_job(self.job, request=self.request)
        self.assertIsNotNone(room)
        self.assertEqual(room.client_id, self.client_user.id)
        self.assertEqual(room.creator_id, self.creator_user.id)
        self.assertEqual(room.job_id, self.job.id)
        self.assertEqual(room.status, WorkRoom.Status.ACTIVE)
        self.assertEqual(room.title, self.job.title)
        self.assertIsNone(room.appointment_id)

    def test_idempotent_for_same_job(self):
        first = ensure_workroom_for_job(self.job, request=self.request)
        second = ensure_workroom_for_job(self.job, request=self.request)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(WorkRoom.objects.filter(job=self.job, status=WorkRoom.Status.ACTIVE).count(), 1)

    def test_skips_when_no_assignee(self):
        self.job.assigned_to = None
        self.job.save(update_fields=["assigned_to"])
        self.assertIsNone(ensure_workroom_for_job(self.job, request=self.request))
        self.assertFalse(WorkRoom.objects.exists())

    def test_notifies_both_parties_on_create(self):
        room = ensure_workroom_for_job(self.job, request=self.request)
        link = f"/workrooms/{room.pk}/"
        self.assertTrue(
            Notification.objects.filter(recipient=self.client_user, title="WorkRoom Opened", link=link).exists()
        )
        self.assertTrue(
            Notification.objects.filter(recipient=self.creator_user, title="WorkRoom Opened", link=link).exists()
        )
