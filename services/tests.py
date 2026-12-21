from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from profiles.models import CreatorProfile
from users.models import User

from .models import CreatorService, Service, ServiceOnboardingRequest


class ServicesTestCase(TestCase):
    def setUp(self):
        # Create users
        self.creator_user = User.objects.create_user(
            username="creator1",
            email="creator1@example.com",
            password="Password123!",
            role=User.Role.CREATOR,
            first_name="John",
            last_name="Mwangi",
        )
        self.client_user = User.objects.create_user(
            username="client1",
            email="client1@example.com",
            password="Password123!",
            role=User.Role.CLIENT,
        )
        self.second_creator_user = User.objects.create_user(
            username="creator2",
            email="creator2@example.com",
            password="Password123!",
            role=User.Role.CREATOR,
            first_name="Grace",
            last_name="Achieng",
        )

        # Create CreatorProfile (is_verified=True for rendering list)
        self.profile = CreatorProfile.objects.create(
            user=self.creator_user,
            is_verified=True,
            city="Nairobi",
            skill_category="COMMERCIAL",
            years_of_experience=9,
            projects_completed=20,
            hourly_rate=5000,
            bio="Specializes in commercial contracts, NDAs, and corporate law.",
        )
        self.second_creator_profile = CreatorProfile.objects.create(
            user=self.second_creator_user,
            is_verified=True,
            city="Nairobi",
            skill_category="AUDIO_MUSIC",
            years_of_experience=6,
            projects_completed=12,
            hourly_rate=3500,
            bio="Helps clients shape clear briefs and content plans.",
        )

        # Get existing seeded services
        self.service1 = Service.objects.get(slug="brand-identity")
        self.service2 = Service.objects.get(slug="web-app-development")
        self.service3 = Service.objects.get(slug="content-copywriting")

        # Create CreatorService (creator offering service1)
        self.creator_service = CreatorService.objects.create(
            creator=self.profile,
            service=self.service1,
            price=6000.00,
            delivery_time_min=2,
            delivery_time_max=4,
            service_tags=["Contracts", "Partnerships"],
            custom_description="Custom commercial contracts and partnership agreements.",
        )
        self.second_creator_service = CreatorService.objects.create(
            creator=self.second_creator_profile,
            service=self.service3,
            price=3500.00,
            custom_description="Consultation and document-readiness support.",
        )

    def test_model_str_methods(self):
        """Test the string representation of models."""
        self.assertEqual(str(self.service1), "Brand Identity Design")
        self.assertIn("John Mwangi - Brand Identity Design", str(self.creator_service))

    def test_unique_constraint(self):
        """Test that a creator can only list a service type once."""
        with self.assertRaises(IntegrityError):
            CreatorService.objects.create(
                creator=self.profile,
                service=self.service1,
                price=5500.00,
            )

    def test_services_index_view(self):
        """Test main services directory lists active services and sidebar counts."""
        response = self.client.get(reverse("services"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "services/index.html")
        self.assertIn("services", response.context)
        self.assertEqual(len(response.context["services"]), 12)
        self.assertIn("counts", response.context)
        self.assertEqual(response.context["counts"]["all"], 12)

    def test_service_detail_view(self):
        """Test specific service detail page and filtering."""
        detail_url = reverse("service_detail", kwargs={"slug": self.service1.slug})
        response = self.client.get(detail_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "services/detail.html")
        self.assertEqual(len(response.context["creator_services"]), 1)
        self.assertEqual(response.context["creator_services"][0].price, 6000.00)
        self.assertEqual(response.context["creator_cards"][0]["delivery_time"], "2 - 4 business days")
        self.assertEqual(response.context["creator_cards"][0]["service_tags"], ["Contracts", "Partnerships"])

        # Filter by search keyword
        response_search = self.client.get(detail_url + "?search=partnership")
        self.assertEqual(len(response_search.context["creator_services"]), 1)

        response_search_none = self.client.get(detail_url + "?search=criminal")
        self.assertEqual(len(response_search_none.context["creator_services"]), 0)

        # Filter by location (city)
        response_city = self.client.get(detail_url + "?city=Nairobi")
        self.assertEqual(len(response_city.context["creator_services"]), 1)

        response_city_mombasa = self.client.get(detail_url + "?city=Mombasa")
        self.assertEqual(len(response_city_mombasa.context["creator_services"]), 0)

        # Filter by experience
        response_exp_gte8 = self.client.get(detail_url + "?experience=8")
        self.assertEqual(len(response_exp_gte8.context["creator_services"]), 1)

        response_exp_1to3 = self.client.get(detail_url + "?experience=1")
        self.assertEqual(len(response_exp_1to3.context["creator_services"]), 0)

    def test_service_detail_only_lists_admin_assigned_creators(self):
        """Service pages should not fall back to unassigned creators."""
        detail_url = reverse("service_detail", kwargs={"slug": self.service2.slug})
        response = self.client.get(detail_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["creator_services"]), 0)
        self.assertEqual(response.context["result_count"], 0)

    def test_manage_services_view_get(self):
        """Creators can view admin-managed service assignments."""
        # Unauthenticated users redirect to login
        response = self.client.get(reverse("manage_services"))
        self.assertEqual(response.status_code, 302)

        # Authenticated creator access
        self.client.force_login(self.creator_user)
        response = self.client.get(reverse("manage_services"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "services/manage.html")
        self.assertEqual(len(response.context["assigned_services"]), 1)

    def test_manage_services_view_post_does_not_self_onboard(self):
        """Creators cannot create or edit service assignments from the dashboard."""
        self.client.force_login(self.creator_user)

        post_data = {
            f"enable_{self.service1.id}": "on",
            f"price_{self.service1.id}": "5800",
            f"description_{self.service1.id}": "Updated contract drafting description.",
            f"enable_{self.service2.id}": "on",
            f"price_{self.service2.id}": "9000",
            f"description_{self.service2.id}": "Offering company registration.",
        }

        response = self.client.post(reverse("manage_services"), post_data)
        self.assertRedirects(response, reverse("manage_services"))

        # Existing admin assignment is unchanged, and no new assignment is created.
        offering1 = CreatorService.objects.get(creator=self.profile, service=self.service1)
        self.assertEqual(offering1.price, 6000.00)
        self.assertEqual(offering1.custom_description, "Custom commercial contracts and partnership agreements.")
        self.assertFalse(CreatorService.objects.filter(creator=self.profile, service=self.service2).exists())

    def test_manage_services_view_post_does_not_delete_assignment(self):
        """Creators cannot remove admin-created service assignments."""
        self.client.force_login(self.creator_user)

        post_data = {
            f"price_{self.service1.id}": "6000",
            f"description_{self.service1.id}": "",
        }

        response = self.client.post(reverse("manage_services"), post_data)
        self.assertRedirects(response, reverse("manage_services"))

        self.assertTrue(CreatorService.objects.filter(creator=self.profile, service=self.service1).exists())

    def test_creator_can_request_service_onboarding(self):
        """Creators can request admin onboarding without creating an assignment."""
        self.client.force_login(self.creator_user)

        response = self.client.post(reverse("manage_services"), {
            "service_id": self.service2.pk,
            "requested_price": "9000",
            "requested_delivery_time_min": "3",
            "requested_delivery_time_max": "5",
            "requested_tags": "Company setup, KRA, Filings",
            "message": "I handle company registration filings.",
        })

        self.assertRedirects(response, reverse("manage_services"))
        request = ServiceOnboardingRequest.objects.get(creator=self.profile, service=self.service2)
        self.assertEqual(request.requested_price, 9000)
        self.assertEqual(request.requested_delivery_time_min, 3)
        self.assertEqual(request.requested_delivery_time_max, 5)
        self.assertEqual(request.requested_tags, ["Company setup", "KRA", "Filings"])
        self.assertEqual(request.status, ServiceOnboardingRequest.Status.PENDING)
        self.assertFalse(CreatorService.objects.filter(creator=self.profile, service=self.service2).exists())

    def test_default_service_limit_marks_extra_request_as_needs_payment(self):
        """The fifth active service request is saved for admin/payment review."""
        extra_services = list(Service.objects.exclude(pk=self.service1.pk).order_by("id")[:4])
        for service in extra_services[:3]:
            CreatorService.objects.create(
                creator=self.profile,
                service=service,
                price=5000,
            )

        self.client.force_login(self.creator_user)
        response = self.client.post(reverse("manage_services"), {
            "service_id": extra_services[3].pk,
            "requested_price": "9000",
        })

        self.assertRedirects(response, reverse("manage_services"))
        request = ServiceOnboardingRequest.objects.get(creator=self.profile, service=extra_services[3])
        self.assertEqual(request.status, ServiceOnboardingRequest.Status.NEEDS_PAYMENT)

    def test_active_assignment_limit_validation(self):
        """Admin assignment validation blocks active services beyond the default free limit."""
        extra_services = list(Service.objects.exclude(pk=self.service1.pk).order_by("id")[:4])
        for service in extra_services[:3]:
            CreatorService.objects.create(
                creator=self.profile,
                service=service,
                price=5000,
            )

        fifth_assignment = CreatorService(
            creator=self.profile,
            service=extra_services[3],
            price=9000,
        )

        with self.assertRaises(ValidationError):
            fifth_assignment.full_clean()

    def test_creator_can_request_custom_service_onboarding(self):
        """Creators can request a new service type through the Other option."""
        self.client.force_login(self.creator_user)

        response = self.client.post(reverse("manage_services"), {
            "service_id": "__other__",
            "requested_service_name": "Data protection compliance",
            "requested_price": "12000",
            "message": "I advise SMEs on privacy policies and data processing terms.",
        })

        self.assertRedirects(response, reverse("manage_services"))
        request = ServiceOnboardingRequest.objects.get(
            creator=self.profile,
            requested_service_name="Data protection compliance",
        )
        self.assertIsNone(request.service)
        self.assertEqual(request.requested_price, 12000)
        self.assertEqual(request.status, ServiceOnboardingRequest.Status.PENDING)

    def test_duplicate_pending_custom_service_request_is_not_created(self):
        """Only one matching pending custom request is allowed per creator."""
        ServiceOnboardingRequest.objects.create(
            creator=self.profile,
            requested_service_name="Data protection compliance",
        )
        self.client.force_login(self.creator_user)

        response = self.client.post(reverse("manage_services"), {
            "service_id": "__other__",
            "requested_service_name": "data protection compliance",
        })

        self.assertRedirects(response, reverse("manage_services"))
        self.assertEqual(
            ServiceOnboardingRequest.objects.filter(
                creator=self.profile,
                service__isnull=True,
                requested_service_name__icontains="data protection compliance",
            ).count(),
            1,
        )

    def test_duplicate_pending_service_onboarding_request_is_not_created(self):
        """Only one pending request per creator and service is allowed."""
        ServiceOnboardingRequest.objects.create(creator=self.profile, service=self.service2)
        self.client.force_login(self.creator_user)

        response = self.client.post(reverse("manage_services"), {
            "service_id": self.service2.pk,
            "requested_price": "9000",
        })

        self.assertRedirects(response, reverse("manage_services"))
        self.assertEqual(
            ServiceOnboardingRequest.objects.filter(creator=self.profile, service=self.service2).count(),
            1,
        )

    def test_staff_manage_services_redirects_to_admin_assignment_list(self):
        """Staff manage assignments in Django admin."""
        staff = User.objects.create_user(
            username="staff",
            email="staff@example.com",
            password="Password123!",
            role=User.Role.CLIENT,
            is_staff=True,
        )

        self.client.force_login(staff)
        response = self.client.get(reverse("manage_services"))

        self.assertRedirects(
            response,
            reverse("admin:services_creatorservice_changelist"),
            fetch_redirect_response=False,
        )

    def test_admin_assignment_add_page_shows_creators_and_requests(self):
        """The add page gives admins registered creators and pending request context."""
        ServiceOnboardingRequest.objects.create(
            creator=self.profile,
            service=self.service2,
            requested_price=9000,
            message="I can handle company onboarding.",
        )
        admin_user = User.objects.create_superuser(
            username="superadmin",
            email="superadmin@example.com",
            password="Password123!",
        )
        self.client.force_login(admin_user)

        response = self.client.get(reverse("admin:services_creatorservice_add"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Requested to Offer Services")
        self.assertContains(response, "Registered Professionals")
        self.assertContains(response, "John Mwangi")

        response_prefilled = self.client.get(
            reverse("admin:services_creatorservice_add") + f"?service={self.service2.pk}&creator={self.profile.pk}"
        )
        self.assertEqual(response_prefilled.status_code, 200)
        self.assertContains(response_prefilled, "Ready to Publish")

    def test_onboarding_request_approve_and_publish_sync(self):
        """Test approving an onboarding request auto-creates an active CreatorService."""
        req = ServiceOnboardingRequest.objects.create(
            creator=self.profile,
            service=self.service2,
            requested_price=12000,
            message="Ready for company registration.",
        )
        offering = req.approve_and_publish()
        self.assertIsNotNone(offering)
        self.assertTrue(offering.is_active)
        self.assertEqual(offering.price, 12000)
        self.assertEqual(req.status, ServiceOnboardingRequest.Status.APPROVED)
