from django.test import TestCase
from django.urls import reverse

from jobs.models import Job
from profiles.models import CreatorProfile
from users.models import User


class ClientJobVisibilityTests(TestCase):
    def setUp(self):
        self.viewer = User.objects.create_user(
            username="jobs_viewer",
            email="jobs-viewer@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.other_client = User.objects.create_user(
            username="jobs_owner",
            email="jobs-owner@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.viewer_job = self.create_job(self.viewer, "My employment contract")
        self.community_job = self.create_job(self.other_client, "Community land matter")
        self.closed_community_job = self.create_job(
            self.other_client,
            "Private completed matter",
            status=Job.Status.COMPLETED,
        )

    def create_job(self, client, title, status=Job.Status.OPEN):
        return Job.objects.create(
            client=client,
            title=title,
            description=f"Details for {title}",
            job_type=Job.JobType.CONSULTING,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            county=CreatorProfile.County.NAIROBI,
            status=status,
        )

    def test_client_default_jobs_page_shows_open_community_jobs(self):
        self.client.force_login(self.viewer)

        response = self.client.get(reverse("jobs_list"))

        self.assertContains(response, self.viewer_job.title)
        self.assertContains(response, self.community_job.title)
        self.assertNotContains(response, self.closed_community_job.title)
        self.assertContains(response, "Community Job")
        self.assertContains(response, "All Open Jobs")
        self.assertContains(response, 'id="jobs-scroll-container"')
        self.assertContains(response, 'id="jobs-infinite-loader"')
        self.assertContains(response, "lg:h-[calc(100dvh-64px)]")
        self.assertContains(response, "lg:overflow-hidden")
        self.assertContains(response, "jobs-hidden-scrollbar")
        self.assertContains(response, "overscroll-behavior: contain")
        self.assertContains(response, "IntersectionObserver")
        self.assertNotContains(response, ">Next</a>")
        self.assertContains(response, "Quick Links")

    def test_client_my_jobs_scope_only_shows_owned_jobs(self):
        self.client.force_login(self.viewer)

        response = self.client.get(reverse("jobs_list"), {"scope": "mine"})

        self.assertContains(response, self.viewer_job.title)
        self.assertNotContains(response, self.community_job.title)
        self.assertContains(response, "My Posted Jobs")

    def test_client_can_view_another_clients_open_job_but_not_closed_job(self):
        self.client.force_login(self.viewer)

        open_response = self.client.get(reverse("job_detail", args=[self.community_job.pk]))
        closed_response = self.client.get(reverse("job_detail", args=[self.closed_community_job.pk]))

        self.assertEqual(open_response.status_code, 200)
        self.assertRedirects(closed_response, reverse("jobs_list"))

    def test_jobs_list_exposes_next_page_for_infinite_scroll(self):
        for index in range(10):
            self.create_job(self.other_client, f"Additional community job {index}")
        self.client.force_login(self.viewer)

        first_page = self.client.get(reverse("jobs_list"))
        second_page = self.client.get(reverse("jobs_list"), {"page": 2})

        self.assertContains(first_page, "data-next-url=\"?page=2")
        self.assertContains(second_page, 'class="job-card')
