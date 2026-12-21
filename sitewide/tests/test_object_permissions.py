from datetime import time, timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from bookings.models import Appointment, AvailabilitySlot
from community.models import Notification
from jobs.models import Job, JobProposal
from marketplace.models import DocumentTemplate, TemplatePurchase
from profiles.models import CreatorProfile
from retainers.models import RetainerPlan, RetainerSubscription
from users.models import User


@override_settings(
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)
class ObjectPermissionRegressionTests(TestCase):
    def setUp(self):
        self.client_owner = User.objects.create_user(
            username='job_owner',
            email='job-owner@example.com',
            password='StrongPass123!',
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.other_client = User.objects.create_user(
            username='job_other_client',
            email='job-other@example.com',
            password='StrongPass123!',
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.professional = User.objects.create_user(
            username='job_creator',
            email='job-creator@example.com',
            password='StrongPass123!',
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        self.other_professional = User.objects.create_user(
            username='job_other_creator',
            email='job-other-creator@example.com',
            password='StrongPass123!',
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        self.profile = CreatorProfile.objects.create(
            user=self.professional,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
        )
        self.other_profile = CreatorProfile.objects.create(
            user=self.other_professional,
            city=CreatorProfile.County.KISUMU,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
        )
        self.job = Job.objects.create(
            client=self.client_owner,
            title='Draft shareholder agreement',
            description='Need a shareholder agreement drafted.',
            job_type=Job.JobType.CONTENT_WRITING,
            skill_category=CreatorProfile.Skill.BUSINESS_CONSULTING,
            county=CreatorProfile.County.NAIROBI,
            status=Job.Status.OPEN,
        )
        self.proposal = JobProposal.objects.create(
            job=self.job,
            professional=self.professional,
            cover_letter='I can help with this matter.',
            proposed_rate=Decimal('15000.00'),
            rate_type=Job.BudgetType.FIXED,
            estimated_duration='5 days',
        )

    def test_other_client_cannot_manage_proposal(self):
        self.client.force_login(self.other_client)

        response = self.client.post(reverse('manage_proposal', args=[self.proposal.pk, 'accept']))

        self.assertEqual(response.status_code, 404)
        self.proposal.refresh_from_db()
        self.job.refresh_from_db()
        self.assertEqual(self.proposal.status, JobProposal.Status.PENDING)
        self.assertEqual(self.job.status, Job.Status.OPEN)
        self.assertIsNone(self.job.assigned_to)

    def test_other_professional_cannot_withdraw_proposal(self):
        self.client.force_login(self.other_professional)

        response = self.client.post(reverse('withdraw_proposal', args=[self.proposal.pk]))

        self.assertEqual(response.status_code, 404)
        self.proposal.refresh_from_db()
        self.assertEqual(self.proposal.status, JobProposal.Status.PENDING)

    def test_other_client_cannot_edit_cancel_complete_or_review_job(self):
        self.job.status = Job.Status.IN_PROGRESS
        self.job.assigned_to = self.professional
        self.job.save(update_fields=['status', 'assigned_to'])
        self.client.force_login(self.other_client)

        edit_response = self.client.post(reverse('edit_job', args=[self.job.pk]), {'title': 'Changed'})
        cancel_response = self.client.post(reverse('cancel_job', args=[self.job.pk]))
        complete_response = self.client.post(reverse('complete_job', args=[self.job.pk]))
        review_response = self.client.post(reverse('review_job', args=[self.job.pk]), {'rating': '5'})

        self.assertEqual(edit_response.status_code, 404)
        self.assertEqual(cancel_response.status_code, 404)
        self.assertEqual(complete_response.status_code, 404)
        self.assertEqual(review_response.status_code, 404)
        self.job.refresh_from_db()
        self.assertEqual(self.job.title, 'Draft shareholder agreement')
        self.assertEqual(self.job.status, Job.Status.IN_PROGRESS)
        self.assertFalse(hasattr(self.job, 'review'))

    def test_template_library_only_shows_current_users_purchases(self):
        own_template = self.create_template(self.profile, 'Lease Review Pack')
        other_template = self.create_template(self.other_profile, 'Probate Toolkit')
        TemplatePurchase.objects.create(
            buyer=self.client_owner,
            template=own_template,
            amount_paid=own_template.price,
            mpesa_reference='DEV-OWN',
            status=TemplatePurchase.Status.COMPLETED,
        )
        TemplatePurchase.objects.create(
            buyer=self.other_client,
            template=other_template,
            amount_paid=other_template.price,
            mpesa_reference='DEV-OTHER',
            status=TemplatePurchase.Status.COMPLETED,
        )
        self.client.force_login(self.client_owner)

        response = self.client.get(reverse('my_template_library'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, own_template.title)
        self.assertNotContains(response, other_template.title)

    def test_creator_cannot_deactivate_another_creators_retainer_plan(self):
        own_plan = RetainerPlan.objects.create(
            creator=self.profile,
            name='Family Priority',
            monthly_rate=Decimal('5000.00'),
            included_hours=2,
        )
        other_plan = RetainerPlan.objects.create(
            creator=self.other_profile,
            name='Corporate Priority',
            monthly_rate=Decimal('10000.00'),
            included_hours=3,
        )
        self.client.force_login(self.professional)

        response = self.client.post(
            reverse('manage_retainer_plans'),
            {'action': 'deactivate', 'plan_id': other_plan.pk},
        )

        self.assertEqual(response.status_code, 200)
        own_plan.refresh_from_db()
        other_plan.refresh_from_db()
        self.assertTrue(own_plan.is_active)
        self.assertTrue(other_plan.is_active)

    def test_my_retainers_only_shows_current_clients_subscriptions(self):
        own_plan = RetainerPlan.objects.create(
            creator=self.profile,
            name='Client Plan',
            monthly_rate=Decimal('5000.00'),
            included_hours=2,
        )
        other_plan = RetainerPlan.objects.create(
            creator=self.other_profile,
            name='Other Client Plan',
            monthly_rate=Decimal('9000.00'),
            included_hours=3,
        )
        RetainerSubscription.objects.create(
            client=self.client_owner,
            plan=own_plan,
            expires_at=timezone.now() + timedelta(days=30),
            amount_paid=own_plan.monthly_rate,
            payment_reference='RET-OWN',
        )
        RetainerSubscription.objects.create(
            client=self.other_client,
            plan=other_plan,
            expires_at=timezone.now() + timedelta(days=30),
            amount_paid=other_plan.monthly_rate,
            payment_reference='RET-OTHER',
        )
        self.client.force_login(self.client_owner)

        response = self.client.get(reverse('my_retainers'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, own_plan.name)
        self.assertNotContains(response, other_plan.name)

    def test_other_client_cannot_access_or_mutate_appointment(self):
        appointment = Appointment.objects.create(
            client=self.client_owner,
            creator=self.profile,
            date=timezone.localdate() + timedelta(days=2),
            time=time(10, 0),
            status=Appointment.Status.COMPLETED,
        )
        self.client.force_login(self.other_client)

        detail_response = self.client.get(reverse('appointment_detail', args=[appointment.pk]))
        cancel_response = self.client.post(reverse('delete_appointment', args=[appointment.pk]))
        reschedule_response = self.client.get(reverse('reschedule_appointment', args=[appointment.pk]))
        review_response = self.client.post(
            reverse('submit_review', args=[appointment.pk]),
            {'rating': '5', 'comment': 'Should not be accepted.'},
        )

        self.assertEqual(detail_response.status_code, 404)
        self.assertEqual(cancel_response.status_code, 404)
        self.assertEqual(reschedule_response.status_code, 404)
        self.assertEqual(review_response.status_code, 404)
        self.assertFalse(hasattr(appointment, 'review'))

    def test_other_creator_cannot_manage_appointment(self):
        appointment = Appointment.objects.create(
            client=self.client_owner,
            creator=self.profile,
            date=timezone.localdate() + timedelta(days=2),
            time=time(10, 0),
            status=Appointment.Status.PENDING,
        )
        self.client.force_login(self.other_professional)

        accept_response = self.client.post(reverse('creator_accept_appointment', args=[appointment.pk]))
        cancel_response = self.client.post(reverse('creator_cancel_appointment', args=[appointment.pk]))
        complete_response = self.client.post(reverse('mark_appointment_complete', args=[appointment.pk]))

        self.assertEqual(accept_response.status_code, 404)
        self.assertEqual(cancel_response.status_code, 404)
        self.assertEqual(complete_response.status_code, 404)
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.PENDING)

    def test_video_call_and_slot_delete_are_limited_to_appointment_participants_and_slot_owner(self):
        appointment = Appointment.objects.create(
            client=self.client_owner,
            creator=self.profile,
            date=timezone.localdate() + timedelta(days=2),
            time=time(10, 0),
            status=Appointment.Status.CONFIRMED,
            meeting_link='https://meet.jit.si/UjuziSpace-secure-room',
        )
        slot = AvailabilitySlot.objects.create(
            creator=self.profile,
            date=timezone.localdate() + timedelta(days=3),
            start_time=time(9, 0),
            end_time=time(9, 30),
        )
        self.client.force_login(self.other_professional)

        video_response = self.client.get(reverse('video_call', args=[appointment.pk]))
        slot_response = self.client.post(reverse('creator_api_delete_slot', args=[slot.pk]))

        self.assertEqual(video_response.status_code, 404)
        self.assertEqual(slot_response.status_code, 403)
        self.assertTrue(AvailabilitySlot.objects.filter(pk=slot.pk).exists())

    def test_users_cannot_read_or_bulk_mark_other_users_notifications(self):
        own_notification = Notification.objects.create(
            recipient=self.client_owner,
            title='Own update',
            message='Visible to owner.',
        )
        other_notification = Notification.objects.create(
            recipient=self.other_client,
            title='Other update',
            message='Should stay private.',
        )
        self.client.force_login(self.client_owner)

        read_response = self.client.get(reverse('mark_notification_read', args=[other_notification.pk]))
        bulk_response = self.client.post(reverse('mark_all_notifications_read'))

        self.assertEqual(read_response.status_code, 404)
        self.assertRedirects(bulk_response, reverse('notifications'))
        own_notification.refresh_from_db()
        other_notification.refresh_from_db()
        self.assertTrue(own_notification.is_read)
        self.assertFalse(other_notification.is_read)

    def create_template(self, author, title):
        return DocumentTemplate.objects.create(
            author=author,
            title=title,
            description=f'{title} description',
            category=DocumentTemplate.Category.CONTRACT_DOC,
            template_file=SimpleUploadedFile(
                f'{title.lower().replace(" ", "-")}.pdf',
                b'%PDF-1.4 object permissions',
                content_type='application/pdf',
            ),
            price=Decimal('500.00'),
            is_approved=True,
            is_active=True,
        )
