from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from content.models import Article
from users.models import User


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
)
class ArticleAuthorBylineTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="article_admin",
            email="article-admin@example.com",
            password="test-password",
        )

    def test_article_admin_uses_author_name_text_input(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse("admin:content_article_add"),
            HTTP_HOST="127.0.0.1",
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="author_name"')
        self.assertContains(response, 'name="author_title"')
        self.assertContains(response, 'name="author_affiliation"')
        self.assertContains(response, 'name="author_image"')
        self.assertContains(response, 'name="author_x_url"')
        self.assertContains(response, 'name="author_facebook_url"')
        self.assertNotContains(response, 'name="author"')
        self.assertContains(response, "Type the public name")

    def test_typed_author_name_is_the_public_byline(self):
        article = Article.objects.create(
            title="A public-interest article",
            content="Article body",
            author_name="Jane Wanjiku",
            author_title="Brand Strategist",
            author_affiliation="Wanjiku & Co. Studio",
        )

        self.assertEqual(article.display_author_name, "Jane Wanjiku")
        self.assertEqual(
            article.display_author_details,
            "Brand Strategist · Wanjiku & Co. Studio",
        )

        response = self.client.get(reverse("article_detail", args=[article.slug]))

        self.assertContains(response, "Jane Wanjiku")
        self.assertContains(response, "Brand Strategist")
        self.assertContains(response, "Wanjiku &amp; Co. Studio")

    def test_optional_writer_photo_and_social_links_render(self):
        article = Article.objects.create(
            title="Article with writer profile",
            content="Article body",
            author_name="Alphonse Wanjira",
            author_image=SimpleUploadedFile(
                "alphonse.gif",
                b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;",
                content_type="image/gif",
            ),
            author_x_url="https://x.com/alphonse",
            author_facebook_url="https://facebook.com/alphonse",
        )

        response = self.client.get(reverse("article_detail", args=[article.slug]))

        self.assertContains(response, article.author_image.url)
        self.assertContains(response, article.author_x_url)
        self.assertContains(response, article.author_facebook_url)
        self.assertContains(response, "Alphonse Wanjira on X")
        self.assertContains(response, "Alphonse Wanjira on Facebook")
