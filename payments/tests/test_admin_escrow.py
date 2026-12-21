from decimal import Decimal

from django.test import Client, TestCase
from django.urls import reverse

from jobs.models import JobMilestone, Job
from users.models import User


class AdminEscrowViewTests(TestCase):
    def setUp(self):
        # create superuser
        self.admin = User.objects.create(
            username='admin',
            email='admin@example.com',
            is_superuser=True,
            is_staff=True,
        )
        import os
        TEST_PASSWORD = os.getenv('TEST_USER_PASSWORD', 'password123')
        self.admin.set_password(TEST_PASSWORD)
        self.admin.save()
        self.client = Client()
        self.client.login(username='admin', password=TEST_PASSWORD)

    def test_escrow_dashboard_accessible(self):
        url = reverse('escrow_dashboard')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        # check context keys
        self.assertIn('total_escrow', resp.context)
        self.assertIn('total_fees', resp.context)

    def test_escrow_csv_export(self):
        url = reverse('escrow_dashboard') + '?export=csv'
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'text/csv')

    def test_escrow_transactions_csv_export(self):
        url = reverse('escrow_dashboard') + '?export=transactions_csv'
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'text/csv')

    def test_escrow_milestone_action_send_reminder(self):
        # Create test data: client, creator, job, milestone
        client_user = User.objects.create(username='client1', email='client@test.com', role='CLIENT')
        creator_user = User.objects.create(username='creator1', email='creator@test.com', role='CREATOR')

        job = Job.objects.create(
            client=client_user,
            assigned_to=creator_user,
            title='Test Job',
            description='Test Description',
            budget_min=Decimal('5000.00'),
            budget_max=Decimal('10000.00'),
            status='ACTIVE'
        )

        milestone = JobMilestone.objects.create(
            job=job,
            title='Test Milestone',
            amount=Decimal('5000.00'),
            status=JobMilestone.Status.PENDING
        )

        url = reverse('escrow_milestone_action')
        resp = self.client.post(url, {
            'milestone_id': milestone.id,
            'action': 'send_reminder'
        })

        self.assertEqual(resp.status_code, 302)  # redirect
        self.assertRedirects(resp, reverse('escrow_dashboard'))

    def test_escrow_milestone_action_flag_dispute(self):
        # Create test milestone
        client_user = User.objects.create(username='client2', email='client2@test.com', role='CLIENT')
        creator_user = User.objects.create(username='creator2', email='creator2@test.com', role='CREATOR')

        job = Job.objects.create(
            client=client_user,
            assigned_to=creator_user,
            title='Test Job 2',
            description='Test Description 2',
            budget_min=Decimal('5000.00'),
            budget_max=Decimal('10000.00'),
            status='ACTIVE'
        )

        milestone = JobMilestone.objects.create(
            job=job,
            title='Test Milestone 2',
            amount=Decimal('5000.00'),
            status=JobMilestone.Status.SUBMITTED
        )

        url = reverse('escrow_milestone_action')
        resp = self.client.post(url, {
            'milestone_id': milestone.id,
            'action': 'flag_dispute'
        })

        self.assertEqual(resp.status_code, 302)
        milestone.refresh_from_db()
        self.assertEqual(milestone.status, JobMilestone.Status.DISPUTED)
