import logging

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify

from content.validators import (
    validate_image_file,
    validate_media_file,
)

logger = logging.getLogger(__name__)


class Article(models.Model):
    """
    Used for knowledge sharing and SEO.
    """

    title = models.CharField(
        max_length=255,
        help_text="Article title"
    )
    slug = models.SlugField(
        max_length=255,
        unique=True,
        blank=True,
        help_text="URL-friendly version of the title"
    )
    content = models.TextField(
        help_text="Full article content with rich formatting"
    )
    image = models.ImageField(
        upload_to='articles/',
        blank=True,
        null=True,
        validators=[validate_image_file],
        help_text="Featured image for the article"
    )
    author = models.ForeignKey('profiles.CreatorProfile',
        on_delete=models.SET_NULL,
        related_name='articles',
        blank=True,
        null=True,
        help_text="Optional linked Ujuzi.Space creator profile"
    )
    author_name = models.CharField(
        max_length=150,
        default="Ujuzi.Space Editorial Team",
        help_text="Public author name displayed on the article"
    )
    author_title = models.CharField(
        max_length=150,
        blank=True,
        help_text="Writer's professional title or occupation"
    )
    author_affiliation = models.CharField(
        max_length=200,
        blank=True,
        help_text="Agency, studio, organization, or other affiliation"
    )
    author_image = models.ImageField(
        upload_to='articles/authors/',
        blank=True,
        null=True,
        validators=[validate_image_file],
        help_text="Optional public photo of the writer"
    )
    author_x_url = models.URLField(
        blank=True,
        help_text="Optional writer profile on X (formerly Twitter)"
    )
    author_facebook_url = models.URLField(
        blank=True,
        help_text="Optional writer Facebook profile or page"
    )
    views = models.PositiveIntegerField(
        default=0,
        help_text="Number of times the article has been viewed"
    )

    class Category(models.TextChoices):
        GUIDE = 'GUIDE', 'Creator Guides'
        INSIGHTS = 'INSIGHTS', 'Industry Insights'
        CASE_STUDY = 'CASE_STUDY', 'Case Studies'
        NEWS = 'NEWS', 'Platform Updates'
        OTHER = 'OTHER', 'Other'

    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.GUIDE,
        help_text="Category for the article and display"
    )
    meta_description = models.CharField(
        max_length=160,
        blank=True,
        null=True,
        help_text="SEO meta description (optimal length: 150-160 characters)"
    )
    is_published = models.BooleanField(
        default=True,
        help_text="Whether this article is visible to the public"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Article"
        verbose_name_plural = "Articles"
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    @property
    def display_author_name(self):
        """Return the typed byline, falling back to a linked legacy author."""
        if self.author_name:
            return self.author_name
        if self.author:
            return self.author.user.display_name
        return "Ujuzi.Space Editorial Team"

    @property
    def display_author_details(self):
        """Combine the writer's occupation and affiliation for the public byline."""
        return " · ".join(filter(None, (self.author_title, self.author_affiliation)))

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
            # Ensure unique slug
            original_slug = self.slug
            counter = 1
            while Article.objects.filter(slug=self.slug).exclude(pk=self.pk).exists():
                self.slug = f"{original_slug}-{counter}"
                counter += 1
        super().save(*args, **kwargs)


class Advertisement(models.Model):
    """
    Paid advertisements for the SkillHub sidebar.
    Supports Image and Video content.
    """
    class MediaType(models.TextChoices):
        IMAGE = 'IMAGE', 'Image'
        VIDEO = 'VIDEO', 'Video'

    advertiser = models.ForeignKey(settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='ads',
        blank=True,
        null=True,
        help_text="Select a registered user, or type a name below"
    )
    advertiser_name = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text="Manual advertiser name (used if no registered user selected above)"
    )
    title = models.CharField(max_length=255, help_text="Internal campaign title")
    media_file = models.FileField(
        upload_to='ads/campaigns/',
        validators=[validate_media_file],
        help_text="Image (JPG/PNG) or Video (MP4) file"
    )
    media_type = models.CharField(
        max_length=10,
        choices=MediaType.choices,
        default=MediaType.IMAGE
    )
    link_url = models.URLField(
        blank=True,
        help_text="External URL to redirect to on click"
    )

    # Scheduling
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()

    is_active = models.BooleanField(default=True)

    # Stats
    views = models.PositiveIntegerField(default=0)
    clicks = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['start_time', 'end_time', 'is_active']),
        ]

    def __str__(self):
        name = self.advertiser.username if self.advertiser else self.advertiser_name or 'Unknown'
        return f"Ad: {self.title} by {name}"

    @property
    def is_currently_active(self):
        now = timezone.now()
        return self.is_active and self.start_time <= now <= self.end_time
