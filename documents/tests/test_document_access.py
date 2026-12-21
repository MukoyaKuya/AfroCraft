from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import Http404
from django.test import RequestFactory, TestCase, override_settings

from documents.models import Document
from documents.services import get_or_create_share_token
from documents.views import (
    document_detail_view,
    document_download_view,
    document_share_view,
    document_shared_download_view,
)
from users.models import User


@override_settings(
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)
class DocumentVaultAccessTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.owner = User.objects.create_user(
            username='document_owner',
            email='owner@example.com',
            password='StrongPass123!',
            role=User.Role.CLIENT,
        )
        self.other_user = User.objects.create_user(
            username='document_intruder',
            email='other@example.com',
            password='StrongPass123!',
            role=User.Role.CLIENT,
        )
        self.document = Document.objects.create(
            user=self.owner,
            title='Lease Agreement',
            file=SimpleUploadedFile(
                'lease.pdf',
                b'%PDF-1.4 vault test',
                content_type='application/pdf',
            ),
        )

    def test_other_user_cannot_view_document_detail(self):
        request = self.factory.get(f'/secure/vault/{self.document.pk}/')
        request.user = self.other_user

        with self.assertRaises(Http404):
            document_detail_view(request, self.document.pk)

    def test_other_user_cannot_create_share_link(self):
        request = self.factory.post(f'/secure/vault/{self.document.pk}/share/')
        request.user = self.other_user

        with self.assertRaises(Http404):
            document_share_view(request, self.document.pk)

    def test_other_user_cannot_download_document(self):
        request = self.factory.get(f'/secure/vault/{self.document.pk}/download/')
        request.user = self.other_user

        with self.assertRaises(Http404):
            document_download_view(request, self.document.pk)

    def test_valid_share_token_can_download_document(self):
        token, _ = get_or_create_share_token(self.document)
        request = self.factory.get(f'/secure/vault/shared/{token}/download/')
        request.user = self.other_user

        response = document_shared_download_view(request, token)

        self.assertEqual(response.status_code, 200)
