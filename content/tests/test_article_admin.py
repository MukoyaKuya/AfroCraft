import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from content.models import Article
from users.models import User

ONE_PIXEL_GIF = (
    b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00"
    b"\xff\xff\xff!\xf9\x04\x01\x00\x00\x00\x00,"
    b"\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
)


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
)
class ArticleAdminSaveTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls._media_root = tempfile.mkdtemp(prefix="ujuzi-test-media-")
        cls._media_override = override_settings(MEDIA_ROOT=cls._media_root)
        cls._media_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._media_override.disable()
        shutil.rmtree(cls._media_root, ignore_errors=True)

    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="article_admin",
            email="article-admin@example.com",
            password="test-password",
        )

    def test_article_admin_add_saves_with_default_byline_when_author_name_blank(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("admin:content_article_add"),
            data={
                "title": "Can mediation resolve a lease dispute?",
                "slug": "",
                "content": "Practical guidance for tenants and landlords.",
                "author_name": "",
                "author_title": "",
                "author_affiliation": "",
                "author_x_url": "",
                "author_facebook_url": "",
                "category": Article.Category.GUIDE,
                "meta_description": "",
                "is_published": "on",
                "_save": "Save",
            },
            HTTP_HOST="127.0.0.1",
        )

        self.assertEqual(response.status_code, 302, response.content[:500])
        self.assertEqual(response["Location"], reverse("admin:content_article_changelist"))
        self.assertNotEqual(response["Location"], reverse("admin:community_question_changelist"))
        article = Article.objects.get(title="Can mediation resolve a lease dispute?")
        self.assertEqual(article.author_name, "Ujuzi.Space Editorial Team")
        self.assertEqual(article.slug, "can-mediation-resolve-a-lease-dispute")

    def test_article_admin_add_persists_featured_image_used_by_article_list(self):
        self.client.force_login(self.admin)
        image = SimpleUploadedFile(
            "article-card.gif",
            ONE_PIXEL_GIF,
            content_type="image/gif",
        )

        response = self.client.post(
            reverse("admin:content_article_add"),
            data={
                "title": "What should tenants document before moving out?",
                "slug": "",
                "content": "A short practical guide for lease exits.",
                "image": image,
                "author_name": "Ujuzi.Space Editorial Team",
                "author_title": "",
                "author_affiliation": "",
                "author_x_url": "",
                "author_facebook_url": "",
                "category": Article.Category.GUIDE,
                "meta_description": "",
                "is_published": "on",
                "_save": "Save",
            },
            HTTP_HOST="127.0.0.1",
        )

        self.assertEqual(response.status_code, 302, response.content[:500])
        self.assertEqual(response["Location"], reverse("admin:content_article_changelist"))
        article = Article.objects.get(title="What should tenants document before moving out?")
        self.assertTrue(article.image)
        self.assertTrue(article.image.name.startswith("articles/article-card"))

        list_response = self.client.get(reverse("article_list"), HTTP_HOST="127.0.0.1")
        self.assertContains(list_response, article.image.url)

    def test_article_admin_add_labels_featured_image_separately_from_writer_photo(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse("admin:content_article_add"), HTTP_HOST="127.0.0.1")

        self.assertContains(response, "Featured article image")
        self.assertContains(response, "Shown on the /articles/ card and article detail hero")
        self.assertContains(response, "Writer photo")
        self.assertContains(response, "This is not used as the article card image")
