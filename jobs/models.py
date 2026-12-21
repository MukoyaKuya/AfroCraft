from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from jobs.validators import validate_cv_file
from profiles.models import County, CreatorProfile
from users.models import User


class Job(models.Model):
    """
    Project/job postings by clients, visible to creators on the job board.
    """

    class JobType(models.TextChoices):
        # Digital Marketplace Project Types
        PROJECT = "PROJECT", "Fixed Scope Project"
        HOURLY_CONTRACT = "HOURLY_CONTRACT", "Hourly Contract"
        WEB_APP = "WEB_APP", "Web & App Development"
        DESIGN_CREATIVE = "DESIGN_CREATIVE", "Design & Creative"
        CONTENT_WRITING = "CONTENT_WRITING", "Content & Copywriting"
        MARKETING_SALES = "MARKETING_SALES", "Marketing & SEO"
        VIDEO_AUDIO = "VIDEO_AUDIO", "Video, 3D & Audio"
        AI_DATA = "AI_DATA", "AI & Data Solutions"
        CONSULTING = "CONSULTING", "Strategy & Consulting"
        OTHER = "OTHER", "Other Work"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open for Proposals"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        EXPIRED = "EXPIRED", "Expired"

    class BudgetType(models.TextChoices):
        FIXED = "FIXED", "Fixed Price"
        HOURLY = "HOURLY", "Hourly Rate"
        NEGOTIABLE = "NEGOTIABLE", "Negotiable"

    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="posted_jobs",
        limit_choices_to={"role": User.Role.CLIENT},
        help_text="Client who posted the job",
    )
    title = models.CharField(max_length=200, help_text="Brief title for the job")
    description = models.TextField(help_text="Detailed description of the work needed")
    job_type = models.CharField(
        max_length=20,
        choices=JobType.choices,
        help_text="Type of project or contract",
    )
    skill_category = models.CharField(
        max_length=20,
        choices=CreatorProfile.Skill.choices,
        help_text="Relevant skill category",
    )
    county = models.CharField(
        max_length=30,
        choices=County.choices,
        help_text="Location where work is needed",
    )
    budget_type = models.CharField(
        max_length=20,
        choices=BudgetType.choices,
        default=BudgetType.NEGOTIABLE,
        help_text="How budget is structured",
    )
    budget_min = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Minimum budget in KES",
    )
    budget_max = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Maximum budget in KES",
    )
    deadline = models.DateField(
        null=True,
        blank=True,
        help_text="When the work needs to be completed by",
    )
    urgency = models.BooleanField(default=False, help_text="Mark as urgent for higher visibility")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
        help_text="Current status of the job",
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_jobs",
        help_text="Professional assigned to this job",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "-created_at"], name="job_status_created_idx"),
            models.Index(fields=["client", "status"], name="job_client_status_idx"),
            models.Index(fields=["skill_category", "status"], name="job_practice_status_idx"),
            models.Index(fields=["county", "status"], name="job_county_status_idx"),
            models.Index(fields=["assigned_to", "status"], name="job_assign_status_idx"),
        ]

    def __str__(self):
        return f"{self.title} ({self.get_status_display()})"

    def is_visible_to(self, user):
        """
        Check if this job/project is visible to a given user.
        """
        if not user.is_authenticated:
            return False
        if user.role == User.Role.CLIENT:
            return self.client == user or self.status == self.Status.OPEN
        return user.is_creator

    def check_and_expire(self):
        """
        Check if an open job has expired (either past its set deadline or older than 4 weeks).
        If expired, transition its status to EXPIRED and save.
        """
        if self.status != self.Status.OPEN:
            return False
        import datetime
        now = timezone.now()
        expiry_date = self.created_at + datetime.timedelta(weeks=4)
        if now >= expiry_date or (self.deadline and now.date() > self.deadline):
            self.status = self.Status.EXPIRED
            self.save(update_fields=["status", "updated_at"])
            return True
        return False

    @property
    def is_expired(self):
        if self.status == self.Status.EXPIRED:
            return True
        if self.status != self.Status.OPEN:
            return False
        import datetime
        now = timezone.now()
        if now >= self.created_at + datetime.timedelta(weeks=4):
            return True
        return bool(self.deadline and now.date() > self.deadline)

    @property
    def proposal_count(self):
        if hasattr(self, "proposals_total"):
            return self.proposals_total
        return self.proposals.count()

    @property
    def budget_display(self):
        if self.budget_type == self.BudgetType.NEGOTIABLE:
            return "Negotiable"
        if self.budget_min and self.budget_max:
            return f"KES {self.budget_min:,.0f} - {self.budget_max:,.0f}"
        if self.budget_min:
            return f"From KES {self.budget_min:,.0f}"
        if self.budget_max:
            return f"Up to KES {self.budget_max:,.0f}"
        return "Not specified"


class JobProposal(models.Model):
    """
    Proposals submitted by Creators for jobs.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Review"
        SHORTLISTED = "SHORTLISTED", "Shortlisted"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"

    job = models.ForeignKey(
        "jobs.Job",
        on_delete=models.CASCADE,
        related_name="proposals",
        help_text="The job this proposal is for",
    )
    professional = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="job_proposals",
        help_text="Creator submitting the proposal",
    )
    cover_letter = models.TextField(help_text="Explain why you're the right fit for this job")
    proposed_rate = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Your proposed rate in KES",
    )
    rate_type = models.CharField(
        max_length=20,
        choices=Job.BudgetType.choices,
        default=Job.BudgetType.FIXED,
        help_text="Is this a fixed price or hourly rate?",
    )
    estimated_duration = models.CharField(
        max_length=100,
        help_text="How long will this work take? e.g., '2 weeks', '3-5 days'",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        help_text="Current status of the proposal",
    )
    client_notes = models.TextField(blank=True, help_text="Notes from the client (private)")
    viewed_by_client = models.BooleanField(
        default=False,
        help_text="Set when the client has acknowledged seeing this proposal (for unread indicators)",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Job Proposal"
        verbose_name_plural = "Job Proposals"
        unique_together = ["job", "professional"]
        indexes = [
            models.Index(fields=["job", "status"], name="jobproposal_job_status_idx"),
            models.Index(fields=["professional", "-created_at"], name="jobproposal_prof_created_idx"),
        ]

    def __str__(self):
        return f"Proposal by {self.professional} for {self.job.title}"

    @property
    def is_pending(self):
        return self.status == self.Status.PENDING


class JobReview(models.Model):
    """
    Reviews for completed jobs.
    Clients rate the professional who completed the job.
    """

    job = models.OneToOneField(
        "jobs.Job",
        on_delete=models.CASCADE,
        related_name="review",
        help_text="The job being reviewed",
    )
    rating = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="Rating from 1 to 5 stars",
    )
    comment = models.TextField(blank=True, help_text="Client's review text")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Job Review"
        verbose_name_plural = "Job Reviews"

    def __str__(self):
        return f"Review for {self.job.title} - {self.rating} stars"


class JobMilestone(models.Model):
    """
    A specific deliverable or phase of a Job that is funded separately.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Funding"
        FUNDED = "FUNDED", "Funded (Escrow)"
        SUBMITTED = "SUBMITTED", "Work Submitted"
        RELEASED = "RELEASED", "Funds Released"
        DISPUTED = "DISPUTED", "Disputed"

    job = models.ForeignKey(
        "jobs.Job",
        on_delete=models.CASCADE,
        related_name="milestones",
        help_text="Parent job",
    )
    title = models.CharField(max_length=255, help_text="Milestone title (e.g. 'First Draft')")
    description = models.TextField(blank=True, help_text="Deliverable details")
    amount = models.DecimalField(max_digits=10, decimal_places=2, help_text="Amount in KES")
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name = "Job Milestone"
        verbose_name_plural = "Job Milestones"

    def __str__(self):
        return f"{self.title} - {self.job.title} ({self.get_status_display()})"


class ExternalJob(models.Model):
    """
    Jobs scraped from external sources (e.g. LinkedIn, BrighterMonday).
    """

    title = models.CharField(max_length=255)
    company = models.CharField(max_length=255)
    location = models.CharField(max_length=255)
    url = models.URLField(help_text="Link to the original job posting")
    source = models.CharField(max_length=50, help_text="e.g., LinkedIn, Fuzu")
    posted_at = models.DateField(default=timezone.now)
    deadline = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "External Job"
        verbose_name_plural = "External Jobs"
        ordering = ["-posted_at"]
        unique_together = ["title", "company", "source"]

    def __str__(self):
        return f"{self.title} at {self.company} ({self.source})"


class PlatformJob(models.Model):
    """
    Jobs at Ujuzi.Space itself (e.g., Software Dev, Marketing).
    """

    class JobType(models.TextChoices):
        FULL_TIME = "FULL_TIME", "Full Time"
        PART_TIME = "PART_TIME", "Part Time"
        CONTRACT = "CONTRACT", "Contract"
        INTERNSHIP = "INTERNSHIP", "Internship"

    title = models.CharField(max_length=255)
    description = models.TextField()
    requirements = models.TextField(help_text="Key requirements for the role")
    location = models.CharField(max_length=100, default="Nairobi, Kenya")
    job_type = models.CharField(max_length=20, choices=JobType.choices, default=JobType.FULL_TIME)
    is_active = models.BooleanField(default=True)
    deadline = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Ujuzi.Space Job"
        verbose_name_plural = "Ujuzi.Space Jobs"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} ({self.get_job_type_display()})"


class JobApplication(models.Model):
    """
    Applications for PlatformJobs (Ujuzi.Space internal roles).
    """

    job = models.ForeignKey("jobs.PlatformJob", on_delete=models.CASCADE, related_name="applications")
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    cv = models.FileField(
        upload_to="applications/cvs/",
        validators=[validate_cv_file],
        help_text="Upload CV in PDF format - PDF only",
    )
    cover_letter = models.TextField()
    applied_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Job Application"
        verbose_name_plural = "Job Applications"
        ordering = ["-applied_at"]

    def __str__(self):
        return f"{self.first_name} {self.last_name} - {self.job.title}"


class JobRejection(models.Model):
    """
    Tracks when a Creator rejects (passes on) a job from the job board.
    This prevents the job from showing up repeatedly to the same professional.
    """

    job = models.ForeignKey(
        "jobs.Job",
        on_delete=models.CASCADE,
        related_name="rejections",
        help_text="The job being rejected",
    )
    professional = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="job_rejections",
        help_text="The creator rejecting the job",
    )
    rejected_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Job Rejection"
        verbose_name_plural = "Job Rejections"
        ordering = ["-rejected_at"]
        unique_together = ["job", "professional"]
        indexes = [
            models.Index(fields=["professional", "-rejected_at"], name="jobrej_prof_date_idx"),
            models.Index(fields=["job", "professional"], name="jobrej_job_prof_idx"),
        ]

    def __str__(self):
        return f"{self.professional.email} rejected {self.job.title}"


# ===========================================================================
# DIGITAL MARKETPLACE DOMAIN ALIASES (AfroCraft)
# ===========================================================================
ProjectJob = Job
ProjectProposal = JobProposal
ProjectMilestone = JobMilestone
ProjectReview = JobReview
ProjectRejection = JobRejection
