import logging

import django
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from profiles.selectors import calculate_creator_earnings, calculate_creator_rating
from profiles.validators import (
    validate_document_file,
    validate_image_file,
)
from users.models import User


def make_check_constraint(condition, name):
    kwargs = {"name": name}
    if django.VERSION >= (5, 1):
        kwargs["condition"] = condition
    else:
        kwargs["check"] = condition
    return models.CheckConstraint(**kwargs)

logger = logging.getLogger(__name__)

# Storage prefixes for private creator documents. New uploads use the first;
# files uploaded before the legal -> creative rename keep their original
# "lawyers/documents/" storage names and are still served from there.
CREATOR_DOCUMENT_PREFIXES = ("creators/documents/", "lawyers/documents/")


class County(models.TextChoices):
    # Major Cities
    NAIROBI = 'NAIROBI', 'Nairobi'
    MOMBASA = 'MOMBASA', 'Mombasa'
    KISUMU = 'KISUMU', 'Kisumu'
    NAKURU = 'NAKURU', 'Nakuru'
    UASIN_GISHU = 'UASIN_GISHU', 'Uasin Gishu (Eldoret)'
    # Coastal Counties
    KILIFI = 'KILIFI', 'Kilifi'
    KWALE = 'KWALE', 'Kwale'
    TAITA_TAVETA = 'TAITA_TAVETA', 'Taita Taveta'
    LAMU = 'LAMU', 'Lamu'
    TANA_RIVER = 'TANA_RIVER', 'Tana River'
    # Central Counties
    KIAMBU = 'KIAMBU', 'Kiambu'
    MURANGA = 'MURANGA', "Murang'a"
    NYERI = 'NYERI', 'Nyeri'
    KIRINYAGA = 'KIRINYAGA', 'Kirinyaga'
    NYANDARUA = 'NYANDARUA', 'Nyandarua'
    # Eastern Counties
    MACHAKOS = 'MACHAKOS', 'Machakos'
    MAKUENI = 'MAKUENI', 'Makueni'
    KITUI = 'KITUI', 'Kitui'
    EMBU = 'EMBU', 'Embu'
    THARAKA_NITHI = 'THARAKA_NITHI', 'Tharaka Nithi'
    MERU = 'MERU', 'Meru'
    ISIOLO = 'ISIOLO', 'Isiolo'
    MARSABIT = 'MARSABIT', 'Marsabit'
    # Western Counties
    KAKAMEGA = 'KAKAMEGA', 'Kakamega'
    BUNGOMA = 'BUNGOMA', 'Bungoma'
    BUSIA = 'BUSIA', 'Busia'
    VIHIGA = 'VIHIGA', 'Vihiga'
    # Nyanza Counties
    SIAYA = 'SIAYA', 'Siaya'
    HOMA_BAY = 'HOMA_BAY', 'Homa Bay'
    MIGORI = 'MIGORI', 'Migori'
    KISII = 'KISII', 'Kisii'
    NYAMIRA = 'NYAMIRA', 'Nyamira'
    # Rift Valley Counties
    KERICHO = 'KERICHO', 'Kericho'
    BOMET = 'BOMET', 'Bomet'
    NAROK = 'NAROK', 'Narok'
    KAJIADO = 'KAJIADO', 'Kajiado'
    NANDI = 'NANDI', 'Nandi'
    BARINGO = 'BARINGO', 'Baringo'
    LAIKIPIA = 'LAIKIPIA', 'Laikipia'
    SAMBURU = 'SAMBURU', 'Samburu'
    ELGEYO_MARAKWET = 'ELGEYO_MARAKWET', 'Elgeyo Marakwet'
    TRANS_NZOIA = 'TRANS_NZOIA', 'Trans Nzoia'
    WEST_POKOT = 'WEST_POKOT', 'West Pokot'
    TURKANA = 'TURKANA', 'Turkana'
    # North Eastern Counties
    GARISSA = 'GARISSA', 'Garissa'
    WAJIR = 'WAJIR', 'Wajir'
    MANDERA = 'MANDERA', 'Mandera'


class SkillCategory(models.Model):
    """
    Normalized digital skill category / skill category / specialization.
    """
    name = models.CharField(max_length=100, unique=True, help_text="Skill category or skill category name")
    slug = models.SlugField(max_length=100, unique=True, help_text="URL-friendly slug")
    description = models.TextField(blank=True, help_text="Description of this specialization")
    icon = models.CharField(max_length=50, blank=True, default="briefcase", help_text="Icon identifier")

    class Meta:
        ordering = ['name']
        verbose_name = "Skill Category"
        verbose_name_plural = "Skill Categories"

    def __str__(self):
        return self.name


class Agency(models.Model):
    """
    Digital agencies and studios that creators can be associated with.
    Managed by Agency Admin, visible to public.
    """
    name = models.CharField(max_length=255, unique=True, help_text="Name of the agency or studio")
    admin = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='managed_agency',
        help_text="Agency owner / administrator account"
    )
    logo = models.ImageField(upload_to='agencies/logos/', blank=True, null=True, validators=[validate_image_file])
    description = models.TextField(blank=True, help_text="About the agency or studio")
    website = models.URLField(blank=True, null=True)
    location = models.CharField(
        max_length=30,
        choices=County.choices,
        blank=True,
        help_text="County / Main Location"
    )
    city = models.CharField(max_length=50, blank=True, help_text="City/Town")

    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    full_address = models.TextField(blank=True, help_text="Full physical address (Building, Floor, Street)")

    # Branding & Social
    banner_image = models.ImageField(
        upload_to='agencies/banners/',
        blank=True,
        null=True,
        validators=[validate_image_file],
        help_text="Header banner image"
    )
    linkedin_url = models.URLField(blank=True, null=True, help_text="LinkedIn Company Page URL")
    twitter_url = models.URLField(blank=True, null=True, help_text="Twitter/X Profile URL")
    github_url = models.URLField(blank=True, null=True, help_text="GitHub or tech profile URL")
    portfolio_url = models.URLField(blank=True, null=True, help_text="Portfolio, Behance or Dribbble URL")

    # Categories / Skills
    skill_categories = models.TextField(
        blank=True,
        help_text="Primary skills or categories (e.g. Web Development, UI/UX Design)"
    )
    skill_categories_rel = models.ManyToManyField(
        'SkillCategory',
        blank=True,
        related_name='agencies',
        help_text="Normalized skill categories associated with this agency"
    )

    creator_count = models.PositiveIntegerField(
        default=0,
        help_text="Number of creators/members in the agency"
    )
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        verbose_name = "Agency"
        verbose_name_plural = "Agencies"

    def __str__(self):
        return self.name

    @property
    def rating(self):
        advs = self.creators.filter(is_verified=True)
        if advs.exists():
            from django.db.models import Avg
            val = advs.aggregate(Avg('rating'))['rating__avg']
            if val and val > 0:
                return round(val, 1)
        return 0.0

    @property
    def review_count(self):
        advs = self.creators.filter(is_verified=True)
        if advs.exists():
            from django.db.models import Sum
            val = advs.aggregate(Sum('review_count'))['review_count__sum']
            if val and val > 0:
                return val
        return 0

    @property
    def actual_creator_count(self):
        return self.creators.count()

    @property
    def skill_category_list(self):
        if not self.skill_categories:
            return ["Web & App Development", "UI/UX Design"]
        return [area.strip() for area in self.skill_categories.split(',') if area.strip()]

    @property
    def slug(self):
        from django.utils.text import slugify
        return slugify(self.name) or "agency"



class AgencyImage(models.Model):
    """
    Studio/office images for an agency gallery.
    """
    agency = models.ForeignKey('Agency',
        on_delete=models.CASCADE,
        related_name='images',
        help_text="Agency this image belongs to"
    )
    image = models.ImageField(
        upload_to='agencies/gallery/',
        validators=[validate_image_file],
        help_text="Office image"
    )
    caption = models.CharField(
        max_length=255,
        blank=True,
        help_text="Optional caption for the image"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
        verbose_name = "Agency Image"
        verbose_name_plural = "Agency Images"

    def __str__(self):
        return f"Image for {self.agency.name}"



class CreatorProfile(models.Model):
    """
    Profile for creators and freelancers with professional details.
    One-to-One relationship with a User whose role is CREATOR.
    """

    # County choices moved to top-level County class

    # Expose the module-level County choices as CreatorProfile.County.
    County = County

    class Skill(models.TextChoices):
        # Digital Marketplace Skills
        WEB_DEV = 'WEB_DEV', 'Web & App Development'
        UI_UX = 'UI_UX', 'UI/UX & Product Design'
        GRAPHIC_DESIGN = 'GRAPHIC_DESIGN', 'Graphic & Brand Identity'
        CONTENT_WRITING = 'CONTENT_WRITING', 'Content & Copywriting'
        DIGITAL_MARKETING = 'DIGITAL_MARKETING', 'Digital Marketing & SEO'
        VIDEO_ANIMATION = 'VIDEO_ANIMATION', 'Video Editing & Animation'
        AI_DATA = 'AI_DATA', 'AI, Machine Learning & Data'
        AUDIO_MUSIC = 'AUDIO_MUSIC', 'Audio & Music Production'
        BUSINESS_CONSULTING = 'BUSINESS_CONSULTING', 'Business & Growth Consulting'
        COMMERCIAL = 'COMMERCIAL', 'E-Commerce & Digital Business'
        VIRTUAL_ASSISTANCE = 'VIRTUAL_ASSISTANCE', 'Virtual Assistance & Operations'
        CYBERSECURITY = 'CYBERSECURITY', 'Cybersecurity & Cloud'
        OTHER = 'OTHER', 'Other Creative Services'

    user = models.OneToOneField(settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='creator_profile',
        limit_choices_to=Q(role=User.Role.CREATOR)
    )

    @property
    def avatar_url(self):
        """Unified property to get the best available profile image URL for this creator."""
        return self.user.avatar_url

    qualification_certificate = models.FileField(
        upload_to='creators/documents/qualifications/',
        null=True,
        blank=True,
        validators=[validate_document_file],
        help_text="Upload Degree or Professional Certification"
    )

    class BackgroundCheckStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
        VERIFIED = 'VERIFIED', 'Verified'
        FAILED = 'FAILED', 'Failed'

    background_check_status = models.CharField(
        max_length=20,
        choices=BackgroundCheckStatus.choices,
        default=BackgroundCheckStatus.PENDING,
        help_text="Status of the manual background verification"
    )
    background_check_notes = models.TextField(
        blank=True,
        default='',
        help_text="Reviewer notes from the most recent manual background check decision"
    )
    # Link to Agency
    agency = models.ForeignKey('Agency',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='creators',
        help_text="Agency the creator works with"
    )
    profile_image = models.ImageField(
        upload_to='creators/profiles/',
        blank=True,
        null=True,
        help_text="Profile picture for the creator",
        validators=[validate_image_file]
    )
    bio = models.TextField(
        blank=True,
        help_text="Professional biography and experience"
    )
    website_url = models.URLField(
        blank=True,
        null=True,
        help_text="Personal or portfolio website URL"
    )
    portfolio_url = models.URLField(
        blank=True,
        null=True,
        help_text="Portfolio, Behance, Dribbble or work showcase URL"
    )
    github_url = models.URLField(
        blank=True,
        null=True,
        help_text="GitHub or code profile URL"
    )
    skills_list = models.TextField(
        blank=True,
        default="",
        help_text="Comma-separated skills (e.g. React, Python, UI/UX, SEO)"
    )
    projects_completed = models.PositiveIntegerField(
        default=0,
        help_text="Total number of digital projects successfully completed"
    )
    linkedin_url = models.URLField(
        blank=True,
        null=True,
        help_text="LinkedIn profile URL"
    )
    is_verified = models.BooleanField(
        default=False,
        help_text="Whether the creator's identity and credentials have been verified"
    )
    rating = models.FloatField(
        default=2.0,
        help_text="Average rating from client reviews (0-5)"
    )
    review_count = models.PositiveIntegerField(
        default=0,
        help_text="Total number of reviews received"
    )
    city = models.CharField(
        max_length=30,
        choices=County.choices,
        default=County.NAIROBI,
        help_text="County where the creator is based"
    )
    skill_category = models.CharField(
        max_length=20,
        choices=Skill.choices,
        default=Skill.OTHER,
        help_text="Primary skill category"
    )
    # Professional details
    years_of_experience = models.PositiveIntegerField(
        default=0,
        help_text="Years of professional experience"
    )
    hourly_rate = models.PositiveIntegerField(
        default=0,
        help_text="Hourly rate in KES"
    )
    phone = models.CharField(
        max_length=20,
        blank=True,
        help_text="Contact phone number"
    )
    languages = models.CharField(
        max_length=100,
        default="English, Swahili",
        help_text="Languages spoken"
    )
    education = models.CharField(
        max_length=200,
        blank=True,
        help_text="Education or training (university, bootcamp, certifications)"
    )

    # Sponsorship & Promotion Fields
    is_featured = models.BooleanField(
        default=False,
        help_text="Manually select this creator to appear on the homepage"
    )
    is_sponsored = models.BooleanField(
        default=False,
        help_text="Is this profile currently sponsored/boosted?"
    )
    is_promoted = models.BooleanField(
        default=False,
        help_text="Creator paid to be promoted to the top of search results"
    )
    likes_count = models.PositiveIntegerField(
        default=0,
        help_text="Number of likes received from users"
    )
    liked_by = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="liked_creators",
        blank=True,
    )
    sponsorship_tier = models.CharField(
        max_length=20,
        null=True,
        blank=True,
        choices=[('WEEKLY', 'Weekly'), ('MONTHLY', 'Monthly')]
    )
    sponsorship_expiry = models.DateTimeField(
        null=True,
        blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['city', 'skill_category'], name='creator_city_practice_idx'),
            models.Index(fields=['is_verified', '-rating'], name='creator_verified_rating_idx'),
            models.Index(fields=['city', 'is_verified', '-rating'], name='creator_city_verif_rate_idx'),
            models.Index(fields=['skill_category', 'is_verified', '-rating'], name='creator_pract_verif_rate_idx'),
            models.Index(fields=['is_sponsored', 'sponsorship_expiry'], name='creator_sponsored_idx'),
            models.Index(fields=['-created_at'], name='creator_created_idx'),
            models.Index(fields=['user'], name='creator_user_idx'),
        ]
        constraints = [
            make_check_constraint(
                Q(rating__gte=0.0) & Q(rating__lte=5.0),
                name='rating_between_zero_and_five'
            ),
            make_check_constraint(
                Q(years_of_experience__gte=0),
                name='years_of_experience_non_negative'
            )
        ]

    def __str__(self):
        return f"{self.user.username} ({self.get_skill_category_display()})"

    @property
    def is_currently_sponsored(self):
        return self.is_sponsored and self.sponsorship_expiry and self.sponsorship_expiry > timezone.now()

    def recalculate_rating(self):
        """
        Recalculate average rating from Appointment Reviews, Job Reviews,
        and Client Recommendations using weighted average.

        Uses selector function to avoid query-heavy business logic in model.
        """
        rating, review_count = calculate_creator_rating(self)
        self.rating = rating
        self.review_count = review_count
        self.save(update_fields=['rating', 'review_count'])

    def calculate_earnings(self):
        """
        Calculate creator's total revenue, platform fees, and available balance.

        Uses selector function to avoid query-heavy business logic in model.
        Returns a dictionary.
        """
        return calculate_creator_earnings(self)

    @property
    def qualification_document_path(self):
        """Path of the qualification certificate relative to its document prefix."""
        name = self.qualification_certificate.name if self.qualification_certificate else ""
        for prefix in CREATOR_DOCUMENT_PREFIXES:
            if name.startswith(prefix):
                return name[len(prefix):]
        return name

    @property
    def skills(self):
        """Return list of parsed individual skills from skills_list."""
        if not self.skills_list:
            return []
        return [s.strip() for s in self.skills_list.split(',') if s.strip()]


class SavedCreator(models.Model):
    """
    Tracks creators saved/liked by users for quick access and ranking.
    """

    client = models.ForeignKey(settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='saved_creators',
        help_text="User who saved/liked the creator"
    )
    creator = models.ForeignKey('CreatorProfile',
        on_delete=models.CASCADE,
        related_name='saved_by',
        help_text="The saved creator profile"
    )
    saved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Saved Creator"
        verbose_name_plural = "Saved Creators"
        unique_together = ['client', 'creator']
        ordering = ['-saved_at']

    def __str__(self):
        return f"{self.client.get_full_name()} saved {self.creator}"



class ProfileView(models.Model):
    """
    Tracks views on creator profiles for analytics.
    """
    creator = models.ForeignKey('CreatorProfile',
        on_delete=models.CASCADE,
        related_name='profile_views',
        help_text="Creator whose profile was viewed"
    )
    viewer = models.ForeignKey(settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        help_text="User who viewed the profile (optional)"
    )
    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text="IP address of the viewer"
    )
    viewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Profile View"
        verbose_name_plural = "Profile Views"
        ordering = ['-viewed_at']
        indexes = [
            models.Index(fields=['creator', '-viewed_at'], name='profileview_creator_viewed_idx'),
        ]






class Review(models.Model):
    appointment = models.OneToOneField('bookings.Appointment',
        on_delete=models.CASCADE,
        related_name='review',
        help_text="The appointment being reviewed"
    )
    rating = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="Rating from 1 to 5 stars"
    )
    comment = models.TextField(
        help_text="Client's review text"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Review {self.rating}* for {self.appointment.creator} by {self.appointment.client}"



class ClientRecommendation(models.Model):
    """
    Standalone client recommendation/review for a creator.
    Allows any authenticated client to leave a star rating and description.
    """
    creator = models.ForeignKey('CreatorProfile',
        on_delete=models.CASCADE,
        related_name='client_recommendations',
        help_text="The creator being recommended"
    )
    client = models.ForeignKey(settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='given_recommendations',
        help_text="The client leaving the recommendation"
    )
    rating = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="Rating from 1 to 5 stars"
    )
    comment = models.TextField(
        help_text="Client's recommendation description"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ['creator', 'client']
        verbose_name = "Client Recommendation"
        verbose_name_plural = "Client Recommendations"

    def __str__(self):
        return f"Recommendation by {self.client.get_full_name()} for {self.creator} - {self.rating}★"



class Sponsorship(models.Model):
    class Tier(models.TextChoices):
        WEEKLY = 'WEEKLY', 'Weekly Boost (KES 1,000)'
        MONTHLY = 'MONTHLY', 'Monthly Boost (KES 3,000)'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        COMPLETED = 'COMPLETED', 'Completed'
        FAILED = 'FAILED', 'Failed'

    creator = models.ForeignKey('CreatorProfile', on_delete=models.CASCADE, related_name='sponsorships')
    tier = models.CharField(max_length=20, choices=Tier.choices)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    transaction_code = models.CharField(max_length=50, unique=True, null=True, blank=True)
    phone_number = models.CharField(max_length=15, help_text="M-Pesa number used", null=True, blank=True)
    status = models.CharField(max_length=20, default=Status.PENDING, choices=Status.choices)

    start_date = models.DateTimeField(null=True, blank=True)
    end_date = models.DateTimeField(null=True, blank=True)

    merchant_request_id = models.CharField(max_length=100, blank=True, null=True)
    checkout_request_id = models.CharField(max_length=100, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['status', '-created_at'], name='sponsorship_status_created_idx'),
        ]

    def __str__(self):
        return f"{self.creator.user.username} - {self.tier} - {self.status}"



class Testimonial(models.Model):
    """
    Client testimonials to build trust and showcase platform success.
    Displayed on homepage and marketing materials.
    """

    client_name = models.CharField(max_length=100, help_text="Client's name (or Anonymous)")
    client_location = models.CharField(max_length=100, blank=True, help_text="e.g., Nairobi, Mombasa")
    client_photo = models.ImageField(upload_to='testimonials/', blank=True, null=True)

    rating = models.IntegerField(
        choices=[(1, '1 Star'), (2, '2 Stars'), (3, '3 Stars'), (4, '4 Stars'), (5, '5 Stars')],
        default=5,
        help_text="Star rating out of 5"
    )

    testimonial_text = models.TextField(help_text="The client's testimonial")

    # Optional: Link to the creator / professional worked with
    creator = models.ForeignKey(settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        limit_choices_to=Q(role=User.Role.CREATOR),
        related_name='testimonials_received'
    )

    # Optional: Link to the service type
    service_type = models.CharField(
        max_length=100,
        blank=True,
        help_text="e.g., Brand Identity, Website Build, Video Edit"
    )

    # Moderation
    is_approved = models.BooleanField(default=True, help_text="Admin approval required")
    is_featured = models.BooleanField(default=True, help_text="Show on homepage")

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    display_order = models.IntegerField(default=0, help_text="Lower numbers show first")

    class Meta:
        verbose_name = "Client Say"
        verbose_name_plural = "Clients Say"
        ordering = ['display_order', '-created_at']
        indexes = [
            models.Index(fields=['is_approved', 'is_featured']),
        ]

    def __str__(self):
        return f"Testimonial from {self.client_name} - {self.rating}★"

    @property
    def star_display(self):
        """Return stars as emoji or HTML"""
        return '★' * self.rating + '☆' * (5 - self.rating)
