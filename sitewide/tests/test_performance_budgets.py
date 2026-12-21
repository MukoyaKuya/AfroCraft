from datetime import date, time, timedelta
from decimal import Decimal

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from bookings.models import Appointment, AvailabilitySlot
from workrooms.models import WorkNote, WorkRoom
from community.models import Answer, Notification, Question
from content.models import Article
from documents.models import Document
from jobs.models import JobMilestone, JobProposal, JobReview, Job
from marketplace.models import DocumentTemplate
from payments.models import Payment, Payout, Wallet, WalletTransaction
from profiles.models import ClientRecommendation, Agency, CreatorProfile, Review, SavedCreator
from security.models import UserReport
from users.models import User


@override_settings(
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)
class PerformanceBudgetTests(TestCase):
    def setUp(self):
        cache.clear()
        # Prime the blocked-IP middleware cache so every test measures the
        # steady-state query count instead of paying a one-off cold lookup
        # depending on which test happens to run first in the process.
        cache.set('ip_blocked_127.0.0.1', False, 300)
        self.client_user = User.objects.create_user(
            username='perf_client',
            email='perf-client@example.com',
            password='StrongPass123!',
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.other_client = User.objects.create_user(
            username='perf_other_client',
            email='perf-other-client@example.com',
            password='StrongPass123!',
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.creator_user = User.objects.create_user(
            username='perf_creator',
            email='perf-creator@example.com',
            password='StrongPass123!',
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        self.creator_profile = CreatorProfile.objects.create(
            user=self.creator_user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            is_verified=True,
        )

    def test_jobs_list_query_budget_stays_flat_with_proposals(self):
        for index in range(12):
            job = self.create_job(self.other_client, f'Community matter {index}')
            JobProposal.objects.create(
                job=job,
                professional=self.creator_user,
                cover_letter='I can assist.',
                proposed_rate=Decimal('7500.00'),
                rate_type=Job.BudgetType.FIXED,
                estimated_duration='3 days',
            )
        self.client.force_login(self.client_user)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('jobs_list'))

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(captured), 16)

    def test_document_vault_query_budget_uses_aggregate_stats(self):
        for index in range(12):
            Document.objects.create(
                user=self.client_user,
                title=f'Vault document {index}',
                category=Document.Category.CONTRACT,
                file=SimpleUploadedFile(
                    f'vault-{index}.pdf',
                    b'%PDF-1.4 performance budget',
                    content_type='application/pdf',
                ),
                is_ai_processed=index % 2 == 0,
                is_shared=index % 3 == 0,
            )
        self.client.force_login(self.client_user)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('document_list'))

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(captured), 9)

    def test_marketplace_list_query_budget_stays_flat_with_authors(self):
        for index in range(14):
            DocumentTemplate.objects.create(
                author=self.creator_profile,
                title=f'Performance template {index}',
                description='Template description.',
                category=DocumentTemplate.Category.CONTRACT_DOC,
                template_file=SimpleUploadedFile(
                    f'perf-template-{index}.pdf',
                    b'%PDF-1.4 marketplace performance',
                    content_type='application/pdf',
                ),
                price=Decimal('500.00'),
                is_approved=True,
                is_active=True,
            )

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('template_list'))

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(captured), 7)

    def test_workroom_list_query_budget_uses_annotated_counts(self):
        for index in range(10):
            room = WorkRoom.objects.create(
                client=self.client_user,
                creator=self.creator_user,
                title=f'Workroom {index}',
            )
            WorkNote.objects.create(room=room, author=self.client_user, content='Update')
        self.client.force_login(self.client_user)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('workroom_list'))

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(captured), 8)

    def test_creator_directory_query_budget_stays_flat_with_profiles(self):
        for index in range(12):
            self.create_creator_with_profile(f'directory_creator_{index}')
        self.client.force_login(self.client_user)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('creators_directory'))

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(captured), 10)

    def test_creator_directory_filtered_query_budget_stays_flat_with_saved_creators(self):
        for index in range(12):
            profile = self.create_creator_with_profile(f'filtered_directory_creator_{index}')
            profile.bio = 'Family law and estate planning'
            profile.hourly_rate = Decimal('5000.00') + index
            profile.years_of_experience = 8
            profile.save(update_fields=['bio', 'hourly_rate', 'years_of_experience'])
            if index < 3:
                SavedCreator.objects.create(client=self.client_user, creator=profile)
        self.client.force_login(self.client_user)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('creators_directory'), {
                'search': 'Family',
                'skill_category': CreatorProfile.Skill.GRAPHIC_DESIGN,
                'city': CreatorProfile.County.NAIROBI,
                'min_price': '1000',
                'max_price': '9000',
                'min_experience': '5',
                'sort': 'experience',
            })

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(captured), 11)

    def test_creator_directory_search_heavy_filters_stay_bounded(self):
        for index in range(18):
            profile = self.create_creator_with_profile(f'heavy_directory_creator_{index}')
            profile.bio = 'Commercial litigation, family mediation, and compliance advisory'
            profile.hourly_rate = Decimal('2500.00') + index
            profile.years_of_experience = 6 + index
            profile.is_sponsored = index < 2
            profile.sponsorship_expiry = timezone.now() + timedelta(days=7)
            profile.save(update_fields=[
                'bio',
                'hourly_rate',
                'years_of_experience',
                'is_sponsored',
                'sponsorship_expiry',
            ])
            if index < 6:
                SavedCreator.objects.create(client=self.client_user, creator=profile)
        self.client.force_login(self.client_user)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('creators_directory'), {
                'search': 'Commercial litigation and compliance advisory' * 8,
                'skill_category': CreatorProfile.Skill.GRAPHIC_DESIGN,
                'city': CreatorProfile.County.NAIROBI,
                'min_price': 'not-a-number',
                'max_price': '9000',
                'min_experience': '5',
                'sort': 'price_low',
                'type': User.Role.CREATOR,
                'page': '2',
            })

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(response.context['search_query']), 200)
        self.assertLessEqual(len(captured), 11)

    def test_creator_detail_query_budget_covers_reviews_and_activity(self):
        Article.objects.create(
            author=self.creator_profile,
            title='Performance article',
            content='Article content',
        )
        question = Question.objects.create(
            author=self.client_user,
            title='How do I review a contract?',
            content='I need help reviewing a contract.',
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
        )
        Answer.objects.create(
            question=question,
            author=self.creator_user,
            content='Review the clauses carefully.',
        )
        appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.creator_profile,
            date=date(2026, 7, 1),
            time=time(10, 0),
            status=Appointment.Status.COMPLETED,
        )
        Review.objects.create(
            appointment=appointment,
            rating=5,
            comment='Very helpful.',
        )
        job = self.create_job(self.client_user, 'Review shareholder agreement')
        job.assigned_to = self.creator_user
        job.status = Job.Status.COMPLETED
        job.save(update_fields=['assigned_to', 'status'])
        JobReview.objects.create(job=job, rating=5, comment='Great work.')
        ClientRecommendation.objects.create(
            creator=self.creator_profile,
            client=self.client_user,
            rating=5,
            comment='Recommended.',
        )
        self.client.force_login(self.client_user)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('creator_detail', args=[self.creator_profile.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(captured), 20)

    def test_dashboard_query_budget_uses_annotated_question_counts(self):
        for index in range(6):
            question = Question.objects.create(
                author=self.client_user,
                title=f'Dashboard question {index}',
                content='Question content',
                skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            )
            Answer.objects.create(
                question=question,
                author=self.creator_user,
                content='Answer content',
            )
        self.client.force_login(self.client_user)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(captured), 9)

    def test_questions_list_query_budget_stays_flat_with_votes_and_answers(self):
        for index in range(12):
            question = Question.objects.create(
                author=self.client_user,
                title=f'Question list item {index}',
                content='Question content',
                skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            )
            question.votes.add(self.creator_user)
            Answer.objects.create(
                question=question,
                author=self.creator_user,
                content='Answer content',
            )
        self.client.force_login(self.client_user)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('questions_list'))

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(captured), 11)

    def test_skill_hub_query_budget_stays_flat_with_feed_activity(self):
        for index in range(12):
            question = Question.objects.create(
                author=self.client_user,
                title=f'Hub post {index}',
                content='Feed content',
                skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            )
            question.votes.add(self.creator_user)
            answer = Answer.objects.create(
                question=question,
                author=self.creator_user,
                content='Comment content',
            )
            Answer.objects.create(
                question=question,
                author=self.client_user,
                parent=answer,
                content='Reply content',
            )
        self.client.force_login(self.client_user)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('skill_hub'))

        self.assertEqual(response.status_code, 200)
        # First-load budget including the one-off last_activity session write
        # (4 queries). Must stay flat as feed activity grows.
        self.assertLessEqual(len(captured), 19)

    def test_client_appointments_query_budget_stays_flat_with_reviews(self):
        for index in range(12):
            appointment = Appointment.objects.create(
                client=self.client_user,
                creator=self.creator_profile,
                date=timezone.localdate() + timedelta(days=index + 1),
                time=time(9, 0),
                status=Appointment.Status.COMPLETED,
            )
            Review.objects.create(
                appointment=appointment,
                rating=5,
                comment='Helpful session.',
            )
        self.client.force_login(self.client_user)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('client_appointments'))

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(captured), 8)

    def test_appointment_detail_query_budget_covers_payment_and_review(self):
        appointment = Appointment.objects.create(
            client=self.client_user,
            creator=self.creator_profile,
            date=timezone.localdate() + timedelta(days=3),
            time=time(10, 0),
            status=Appointment.Status.COMPLETED,
            meeting_link='https://meet.jit.si/UjuziSpace-performance',
        )
        Payment.objects.create(
            appointment=appointment,
            amount=Decimal('1500.00'),
            phone_number='254700000000',
            status=Payment.Status.COMPLETED,
            transaction_code='PERF-DETAIL-1',
        )
        Review.objects.create(
            appointment=appointment,
            rating=5,
            comment='Useful appointment.',
        )
        self.client.force_login(self.client_user)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('appointment_detail', args=[appointment.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(captured), 8)

    def test_creator_appointments_query_budget_stays_flat_with_slots(self):
        start_date = timezone.localdate() + timedelta(days=1)
        for index in range(12):
            Appointment.objects.create(
                client=self.client_user,
                creator=self.creator_profile,
                date=start_date + timedelta(days=index),
                time=time(10, 0),
                status=Appointment.Status.CONFIRMED if index % 2 else Appointment.Status.PENDING,
            )
            AvailabilitySlot.objects.create(
                creator=self.creator_profile,
                date=start_date + timedelta(days=index),
                start_time=time(10, 0),
                end_time=time(10, 30),
                is_booked=index % 2 == 0,
            )
        self.client.force_login(self.creator_user)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('creator_appointments'))

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(captured), 12)

    def test_calendar_query_budget_stays_flat_for_client_and_creator(self):
        start_date = timezone.localdate() + timedelta(days=1)
        for index in range(16):
            Appointment.objects.create(
                client=self.client_user,
                creator=self.creator_profile,
                date=start_date + timedelta(days=index),
                time=time(9, 0),
                status=Appointment.Status.CONFIRMED,
                meeting_link=f'https://meet.jit.si/UjuziSpace-calendar-{index}',
            )

        self.client.force_login(self.client_user)
        with CaptureQueriesContext(connection) as client_captured:
            client_response = self.client.get(reverse('calendar'))

        self.client.force_login(self.creator_user)
        with CaptureQueriesContext(connection) as creator_captured:
            creator_response = self.client.get(reverse('calendar'))

        self.assertEqual(client_response.status_code, 200)
        self.assertEqual(creator_response.status_code, 200)
        self.assertLessEqual(len(client_captured), 7)
        # The creator path legitimately fetches the CreatorProfile once.
        self.assertLessEqual(len(creator_captured), 8)

    def test_notifications_query_budget_and_page_size_stay_bounded(self):
        for index in range(45):
            Notification.objects.create(
                recipient=self.client_user,
                title=f'Notification {index}',
                message='Platform update',
                is_read=index % 2 == 0,
            )
        self.client.force_login(self.client_user)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('notifications'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['notifications']), 30)
        # Budget: session + user + paginator count + unread count +
        # notifications page + last_activity update (+ session save wrapped
        # in a savepoint). Must stay flat regardless of row count.
        self.assertLessEqual(len(captured), 9)

    def test_notifications_polling_query_budget_and_payload_stay_bounded(self):
        for index in range(60):
            Notification.objects.create(
                recipient=self.client_user,
                title=f'Own notification {index}',
                message='Platform update',
                is_read=index % 2 == 0,
            )
            Notification.objects.create(
                recipient=self.other_client,
                title=f'Other notification {index}',
                message='Private update',
                is_read=False,
            )
        self.client.force_login(self.client_user)
        # Warm-up request: polling is repeated by nature, so measure the
        # steady state after the debounced last_activity write has happened.
        self.client.get(reverse('get_notifications'))

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('get_notifications'))

        payload = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(payload['notifications']), 5)
        self.assertEqual(payload['unread_count'], 30)
        self.assertTrue(all(item['title'].startswith('Own notification') for item in payload['notifications']))
        self.assertLessEqual(len(captured), 7)

    def test_admin_appointments_query_budget_loads_creator_users(self):
        admin = User.objects.create_superuser(
            username='perf_admin',
            email='perf-admin@example.com',
            password='StrongPass123!',
        )
        for index in range(12):
            Appointment.objects.create(
                client=self.client_user,
                creator=self.creator_profile,
                date=timezone.localdate() + timedelta(days=index + 1),
                time=time(11, 0),
                status=Appointment.Status.CONFIRMED,
            )
        self.client.force_login(admin)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('admin_appointments'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.creator_user.get_full_name())
        self.assertLessEqual(len(captured), 8)

    def test_admin_dashboard_query_budget_uses_aggregates_and_capped_recent_users(self):
        admin = User.objects.create_superuser(
            username='perf_admin_dashboard',
            email='perf-admin-dashboard@example.com',
            password='StrongPass123!',
        )
        for index in range(12):
            user = User.objects.create_user(
                username=f'admin_recent_user_{index}',
                email=f'admin-recent-{index}@example.com',
                password='StrongPass123!',
                role=User.Role.CLIENT if index % 2 else User.Role.CREATOR,
                is_email_verified=True,
            )
            if user.role == User.Role.CREATOR:
                CreatorProfile.objects.create(user=user)
        for index in range(8):
            Appointment.objects.create(
                client=self.client_user,
                creator=self.creator_profile,
                date=timezone.localdate() + timedelta(days=index + 1),
                time=time(11, 0),
                status=Appointment.Status.COMPLETED if index % 2 else Appointment.Status.PENDING,
            )
        self.client.force_login(admin)

        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse('admin_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(response.context['recent_users']), 5)
        self.assertLessEqual(len(captured), 15)

    def test_admin_operational_dashboards_query_budgets_stay_bounded(self):
        admin = User.objects.create_superuser(
            username='perf_admin_ops',
            email='perf-admin-ops@example.com',
            password='StrongPass123!',
        )
        wallet = Wallet.objects.create(user=self.creator_user, balance=Decimal('5000.00'))
        for index in range(12):
            agency = Agency.objects.create(
                name=f'Performance Agency {index}',
                email=f'agency-{index}@example.com',
                city='Nairobi',
                is_verified=index % 2 == 0,
            )
            payout = Payout.objects.create(
                creator=self.creator_profile,
                amount=Decimal('1000.00') + index,
                mpesa_number='254700000000',
                status=Payout.Status.PENDING if index % 2 else Payout.Status.PROCESSED,
            )
            UserReport.objects.create(
                reporter=self.client_user,
                reported_user=self.creator_user,
                category=UserReport.Category.OTHER,
                description=f'Report {index}',
                status=UserReport.Status.PENDING,
            )
            WalletTransaction.objects.create(
                wallet=wallet,
                amount=Decimal('250.00') + index,
                transaction_type=(
                    WalletTransaction.TransactionType.EARNING
                    if index % 2 else WalletTransaction.TransactionType.FEE
                ),
                reference=f'OPS-{index}',
            )
            job = self.create_job(self.client_user, f'Escrow matter {index}')
            job.assigned_to = self.creator_user
            job.save(update_fields=['assigned_to'])
            JobMilestone.objects.create(
                job=job,
                title=f'Milestone {index}',
                amount=Decimal('2000.00') + index,
                status=JobMilestone.Status.FUNDED if index % 2 else JobMilestone.Status.SUBMITTED,
            )
            self.assertIsNotNone(agency.pk)
            self.assertIsNotNone(payout.pk)

        self.client.force_login(admin)
        cases = {
            'admin_users': ({'role': 'creator', 'q': 'perf'}, 9),
            'admin_agencies': ({'status': 'pending'}, 8),
            'admin_payouts': ({}, 8),
            'admin_analytics': ({}, 14),
            'admin_reports': ({'status': UserReport.Status.PENDING}, 8),
            'escrow_dashboard': ({'status': JobMilestone.Status.FUNDED}, 18),
        }

        for route_name, (params, budget) in cases.items():
            with self.subTest(route_name=route_name):
                with CaptureQueriesContext(connection) as captured:
                    response = self.client.get(reverse(route_name), params)

                self.assertEqual(response.status_code, 200)
                self.assertLessEqual(len(captured), budget)

    def create_job(self, client, title):
        return Job.objects.create(
            client=client,
            title=title,
            description=f'Details for {title}',
            job_type=Job.JobType.CONSULTING,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            county=CreatorProfile.County.NAIROBI,
            status=Job.Status.OPEN,
        )

    def create_creator_with_profile(self, username):
        user = User.objects.create_user(
            username=username,
            email=f'{username}@example.com',
            password='StrongPass123!',
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        return CreatorProfile.objects.create(
            user=user,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            rating=4.5,
            review_count=3,
            is_verified=True,
        )
