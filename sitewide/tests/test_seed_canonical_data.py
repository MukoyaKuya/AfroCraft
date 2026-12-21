import shutil
import tempfile
from io import StringIO

from django.core.management import call_command
from django.test import TestCase, override_settings

from bookings.models import Appointment
from community.models import Question
from content.models import Article
from documents.models import Document
from jobs.models import Job
from payments.models import Payment
from profiles.models import CreatorProfile
from services.models import CreatorService
from users.models import User


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
)
class SeedCanonicalDataCommandTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls._media_root = tempfile.mkdtemp(prefix="ujuzi-canonical-media-")
        cls._media_override = override_settings(MEDIA_ROOT=cls._media_root)
        cls._media_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._media_override.disable()
        shutil.rmtree(cls._media_root, ignore_errors=True)

    def test_seed_canonical_data_is_repeatable_and_covers_core_domains(self):
        call_command("seed_canonical_data", "--reset", stdout=StringIO())
        call_command("seed_canonical_data", "--reset", stdout=StringIO())

        self.assertEqual(User.objects.filter(username__startswith="canonical_").count(), 5)
        self.assertEqual(CreatorProfile.objects.filter(user__username__startswith="canonical_").count(), 2)
        self.assertGreaterEqual(CreatorService.objects.filter(service__slug__startswith="canonical-").count(), 3)
        self.assertTrue(Question.objects.filter(title__startswith="[CANON]").exists())
        self.assertTrue(Appointment.objects.filter(client__username="canonical_client_amina").exists())
        self.assertTrue(Payment.objects.filter(transaction_code="CANONPAY001").exists())
        self.assertTrue(Document.objects.filter(title="[CANON] Project Brief Notes").exists())
        self.assertTrue(Job.objects.filter(title__startswith="[CANON]").exists())

        article = Article.objects.get(slug="canonical-creative-brief-guide")
        self.assertTrue(article.image)
        self.assertIn("articles/canonical-creative-brief.gif", article.image.name)

    def test_seed_canonical_data_dry_run_rolls_back(self):
        call_command("seed_canonical_data", "--dry-run", stdout=StringIO())

        self.assertFalse(User.objects.filter(username__startswith="canonical_").exists())
        self.assertFalse(Article.objects.filter(slug__startswith="canonical-").exists())
