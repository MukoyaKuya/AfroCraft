from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from community.models import Notification
from jobs.models import Job, JobMilestone
from users.models import User

TEST_PASSWORD = 'password123'

class MpesaIntegrationTests(TestCase):
    def setUp(self):
        # client who will initiate payment
        # Note: add a CreatorProfile (phone is stored on the profile) — create the user as CREATOR so the profile is allowed
        self.client_user = User.objects.create(username='clientmpesa', email='clientmpesa@example.com', role='CREATOR')
        self.client_user.set_password(TEST_PASSWORD)
        self.client_user.save()

        # Create a CreatorProfile for phone storage
        from profiles.models import CreatorProfile
        CreatorProfile.objects.create(user=self.client_user, phone='254712345678')

        # creator who receives notifications
        self.creator = User.objects.create(username='advmpesa', email='advmpesa@example.com', role='CREATOR')

        # create a job and milestone
        self.job = Job.objects.create(
            client=self.client_user,
            assigned_to=self.creator,
            title='MPesa Job',
            description='Testing M-Pesa integration',
            budget_min=Decimal('100.00'),
            budget_max=Decimal('1000.00'),
            status='ACTIVE'
        )

        self.milestone = JobMilestone.objects.create(
            job=self.job,
            title='MPesa Milestone',
            amount=Decimal('150.00'),
            status=JobMilestone.Status.PENDING
        )

    @patch('payments.providers.mpesa.MpesaService')
    def test_fund_milestone_stk_prompt_success_leaves_milestone_pending(self, mock_mpesa_cls):
        # Configure mock M-Pesa service to simulate successful STK push
        mock_instance = mock_mpesa_cls.return_value
        mock_instance.stk_push.return_value = {'ResponseCode': '0', 'CheckoutRequestID': 'MOCK_CHECKOUT_ID'}

        # login as client and POST to fund endpoint
        logged_in = self.client.login(username=self.client_user.username, password=TEST_PASSWORD)
        self.assertTrue(logged_in)

        url = reverse('fund_milestone', args=[self.milestone.id])
        resp = self.client.post(url, follow=True)

        # STK prompt acceptance is not payment confirmation; callback-backed
        # reconciliation must mark the milestone as funded later.
        self.milestone.refresh_from_db()
        self.assertEqual(self.milestone.status, JobMilestone.Status.PENDING)
        notif = Notification.objects.filter(recipient=self.creator, title__icontains='Milestone Funded').first()
        self.assertIsNone(notif)

        # Check that the view showed a success message
        messages = list(resp.context.get('messages', []))
        self.assertTrue(any('payment prompt sent' in str(m.message).lower() for m in messages))

    @patch('payments.providers.mpesa.MpesaService')
    def test_fund_milestone_failure_response(self, mock_mpesa_cls):
        mock_instance = mock_mpesa_cls.return_value
        mock_instance.stk_push.return_value = {'ResponseCode': '1', 'errorMessage': 'Insufficient funds'}

        logged_in = self.client.login(username=self.client_user.username, password=TEST_PASSWORD)
        self.assertTrue(logged_in)

        url = reverse('fund_milestone', args=[self.milestone.id])
        resp = self.client.post(url, follow=True)

        # milestone should remain PENDING
        self.milestone.refresh_from_db()
        self.assertEqual(self.milestone.status, JobMilestone.Status.PENDING)

        messages = list(resp.context.get('messages', []))
        self.assertTrue(any('failed to initiate payment' in str(m.message).lower() or 'failed to initiate' in str(m.message).lower() for m in messages))

    @patch('payments.providers.mpesa.MpesaService')
    def test_fund_milestone_exception(self, mock_mpesa_cls):
        mock_instance = mock_mpesa_cls.return_value
        mock_instance.stk_push.side_effect = Exception('API Error')

        logged_in = self.client.login(username=self.client_user.username, password=TEST_PASSWORD)
        self.assertTrue(logged_in)

        url = reverse('fund_milestone', args=[self.milestone.id])
        resp = self.client.post(url, follow=True)

        # milestone should remain PENDING
        self.milestone.refresh_from_db()
        self.assertEqual(self.milestone.status, JobMilestone.Status.PENDING)

        messages = list(resp.context.get('messages', []))
        self.assertTrue(any('failed to initiate payment' in str(m.message).lower() or 'failed' in str(m.message).lower() for m in messages))

    @patch('payments.providers.mpesa.MpesaService')
    def test_initiate_sponsorship_success(self, mock_mpesa_cls):
        # Create creator user (with profile) and login
        creator_user = User.objects.create(username='sponsor_adv', email='sponsor@example.com', role='CREATOR')
        creator_user.set_password(TEST_PASSWORD)
        creator_user.save()
        from profiles.models import CreatorProfile, Sponsorship
        CreatorProfile.objects.create(user=creator_user, phone='254723456789')

        # Mock Mpesa to return success
        mock_instance = mock_mpesa_cls.return_value
        mock_instance.stk_push.return_value = {'ResponseCode': '0', 'CheckoutRequestID': 'SPONSOR_MOCK_ID'}

        logged_in = self.client.login(username=creator_user.username, password=TEST_PASSWORD)
        self.assertTrue(logged_in)

        url = reverse('initiate_sponsorship')
        resp = self.client.post(url, {'tier': 'WEEKLY', 'phone_number': '+254723456789'}, follow=True)

        # Sponsorship should be created
        sponsorship = Sponsorship.objects.filter(creator__user=creator_user).first()
        self.assertIsNotNone(sponsorship)
        self.assertEqual(sponsorship.status, Sponsorship.Status.PENDING)
        self.assertTrue(sponsorship.transaction_code.startswith('PENDING-'))

        messages = list(resp.context.get('messages', []))
        self.assertTrue(any('payment prompt' in str(m.message).lower() for m in messages))

    @patch('payments.providers.mpesa.MpesaService')
    def test_initiate_sponsorship_failure(self, mock_mpesa_cls):
        creator_user = User.objects.create(username='sponsor_adv2', email='sponsor2@example.com', role='CREATOR')
        creator_user.set_password(TEST_PASSWORD)
        creator_user.save()
        from profiles.models import CreatorProfile, Sponsorship
        CreatorProfile.objects.create(user=creator_user, phone='254723456780')

        mock_instance = mock_mpesa_cls.return_value
        mock_instance.stk_push.return_value = {'ResponseCode': '1', 'ResponseDescription': 'Declined'}

        logged_in = self.client.login(username=creator_user.username, password=TEST_PASSWORD)
        self.assertTrue(logged_in)

        url = reverse('initiate_sponsorship')
        resp = self.client.post(url, {'tier': 'MONTHLY', 'phone_number': '0723456780'}, follow=True)

        sponsorship = Sponsorship.objects.filter(creator__user=creator_user).first()
        self.assertIsNone(sponsorship)

        messages = list(resp.context.get('messages', []))
        self.assertTrue(any('failed' in str(m.message).lower() or 'declined' in str(m.message).lower() for m in messages))
