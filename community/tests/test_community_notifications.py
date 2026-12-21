from django.test import TestCase
from django.urls import reverse

from community.models import Notification
from jobs.models import Job
from messaging.models import Message
from profiles.models import CreatorProfile
from users.models import User


class CommunityNotificationViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="notif_user",
            email="notif-user@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        self.other_user = User.objects.create_user(
            username="notif_other",
            email="notif-other@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        CreatorProfile.objects.create(
            user=self.user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.BUSINESS_CONSULTING,
        )

    def test_notifications_api_returns_current_users_recent_notifications(self):
        for index in range(6):
            Notification.objects.create(
                recipient=self.user,
                title=f"Own notification {index}",
                message="Hello",
            )
        Notification.objects.create(recipient=self.other_user, title="Other notification", message="Nope")
        self.client.force_login(self.user)

        response = self.client.get(reverse("get_notifications"))

        payload = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["unread_count"], 6)
        self.assertEqual(len(payload["notifications"]), 5)
        self.assertTrue(all(item["title"].startswith("Own notification") for item in payload["notifications"]))

    def test_notification_badge_caps_large_counts(self):
        for index in range(101):
            Notification.objects.create(recipient=self.user, title=f"N{index}", message="Hello")
        self.client.force_login(self.user)

        response = self.client.get(reverse("get_notifications_badge"))

        self.assertContains(response, "99+")

    def test_mark_notification_read_redirects_to_owned_link(self):
        notification = Notification.objects.create(
            recipient=self.user,
            title="Linked notification",
            message="Open it",
            link="/dashboard/",
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("mark_notification_read", args=[notification.pk]))

        notification.refresh_from_db()
        self.assertRedirects(response, "/dashboard/", fetch_redirect_response=False)
        self.assertTrue(notification.is_read)

    def test_user_status_combines_notifications_messages_and_matching_jobs(self):
        client_user = User.objects.create_user(
            username="notif_client",
            email="notif-client@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        Notification.objects.create(recipient=self.user, title="Unread", message="Hello")
        Message.objects.create(sender=self.other_user, recipient=self.user, content="Ping")
        Job.objects.create(
            client=client_user,
            title="Corporate advisory",
            description="Need help",
            job_type=Job.JobType.CONSULTING,
            skill_category=CreatorProfile.Skill.BUSINESS_CONSULTING,
            county=CreatorProfile.County.NAIROBI,
            status=Job.Status.OPEN,
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("get_user_status"))

        self.assertEqual(response.json(), {"notif_count": 1, "msg_count": 1, "jobs_count": 1})

    def test_user_status_counts_jobs_visible_on_board_not_just_same_skill_category(self):
        viewer = User.objects.create_user(
            username="board_viewer",
            email="board-viewer@example.com",
            password="StrongPass123!",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        User.objects.create_user(
            username="board_client",
            email="board-client@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        CreatorProfile.objects.create(
            user=viewer,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.AUDIO_MUSIC,
        )
        Job.objects.create(
            client=self.other_user,
            title="Corporate advisory",
            description="Need help",
            job_type=Job.JobType.CONSULTING,
            skill_category=CreatorProfile.Skill.BUSINESS_CONSULTING,
            county=CreatorProfile.County.NAIROBI,
            status=Job.Status.OPEN,
        )
        self.client.force_login(viewer)

        response = self.client.get(reverse("get_user_status"))

        self.assertEqual(response.json()["jobs_count"], 1)
