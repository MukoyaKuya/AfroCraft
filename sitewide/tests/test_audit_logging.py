from decimal import Decimal
from unittest.mock import patch

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from documents.models import Document
from jobs.models import Job, JobProposal
from profiles.models import CreatorProfile
from security.models import AuditLog
from users.models import User
from workrooms.models import WorkRoom


@override_settings(
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)
class AuditLoggingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client_user = User.objects.create_user(
            username='audit_client',
            email='audit-client@example.com',
            password='StrongPass123!',
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.creator_user = User.objects.create_user(
            username='audit_creator',
            email='audit-creator@example.com',
            password='StrongPass123!',
            role=User.Role.CREATOR,
            is_email_verified=True,
        )

    def test_document_share_access_and_delete_are_audited(self):
        document = Document.objects.create(
            user=self.client_user,
            title='Audit Lease',
            file=SimpleUploadedFile(
                'audit-lease.pdf',
                b'%PDF-1.4 audit logging',
                content_type='application/pdf',
            ),
        )
        self.client.force_login(self.client_user)

        share_response = self.client.post(reverse('document_share', args=[document.pk]))
        share_token = share_response.json()['share_url'].rstrip('/').split('/')[-1]
        shared_response = self.client.get(reverse('document_shared', args=[share_token]))
        delete_response = self.client.post(reverse('document_delete', args=[document.pk]))

        self.assertEqual(share_response.status_code, 200)
        self.assertEqual(shared_response.status_code, 200)
        self.assertEqual(delete_response.status_code, 302)
        self.assert_audit_event('document_share_link_created', 'Document', document.pk)
        self.assert_audit_event('document_shared_link_accessed', 'Document', document.pk)
        self.assert_audit_event('document_deleted', 'Document', document.pk)

    @patch('jobs.services.EmailService.send_proposal_accepted')
    def test_job_proposal_acceptance_is_audited(self, send_email):
        job = Job.objects.create(
            client=self.client_user,
            title='Audit employment matter',
            description='Need representation.',
            job_type=Job.JobType.CONSULTING,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            county=CreatorProfile.County.NAIROBI,
            status=Job.Status.OPEN,
        )
        proposal = JobProposal.objects.create(
            job=job,
            professional=self.creator_user,
            cover_letter='I can assist.',
            proposed_rate=Decimal('12000.00'),
            rate_type=Job.BudgetType.FIXED,
            estimated_duration='1 week',
        )
        self.client.force_login(self.client_user)

        response = self.client.post(reverse('manage_proposal', args=[proposal.pk, 'accept']))

        self.assertEqual(response.status_code, 302)
        self.assert_audit_event('proposal_accepted', 'JobProposal', proposal.pk)
        proposal.refresh_from_db()
        job.refresh_from_db()
        self.assertEqual(proposal.status, JobProposal.Status.ACCEPTED)
        self.assertEqual(job.status, Job.Status.IN_PROGRESS)
        send_email.assert_called_once()

    def test_workroom_note_and_close_are_audited(self):
        room = WorkRoom.objects.create(
            client=self.client_user,
            creator=self.creator_user,
            title='Audit workroom',
        )

        self.client.force_login(self.client_user)
        note_response = self.client.post(reverse('add_work_note', args=[room.pk]), {'content': 'Client update'})

        self.client.force_login(self.creator_user)
        close_response = self.client.post(reverse('close_workroom', args=[room.pk]))

        self.assertEqual(note_response.status_code, 302)
        self.assertEqual(close_response.status_code, 302)
        self.assert_audit_event('work_note_added', 'WorkRoom', room.pk)
        self.assert_audit_event('workroom_closed', 'WorkRoom', room.pk)

    def assert_audit_event(self, event_type, resource_type, resource_id):
        self.assertTrue(
            AuditLog.objects.filter(
                action='security_event',
                resource_type=resource_type,
                resource_id=str(resource_id),
                details__event_type=event_type,
            ).exists(),
            f'Missing audit event {event_type} for {resource_type} {resource_id}',
        )
