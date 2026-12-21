import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from users.models import User


class AvailabilitySlot(models.Model):
    """
    Specific time slot created by a creator for client bookings.
    """

    creator = models.ForeignKey(
        "profiles.CreatorProfile",
        on_delete=models.CASCADE,
        related_name="availability_slots",
    )
    date = models.DateField(help_text="Date of availability")
    start_time = models.TimeField(help_text="Start time of the slot")
    end_time = models.TimeField(help_text="End time of the slot (usually start_time + 30 mins)")
    is_booked = models.BooleanField(
        default=False,
        help_text="Whether this slot has been booked by a client",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date", "start_time"]
        unique_together = ("creator", "date", "start_time")

    def __str__(self):
        return f"{self.creator.user.username} - {self.date} {self.start_time}"


class Appointment(models.Model):
    """
    Booking appointment between a client and a creator.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Payment"
        CONFIRMED = "CONFIRMED", "Confirmed"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="client_appointments",
        limit_choices_to={"role": User.Role.CLIENT},
        help_text="Client who booked the appointment",
    )
    creator = models.ForeignKey(
        "profiles.CreatorProfile",
        on_delete=models.CASCADE,
        related_name="creator_appointments",
        help_text="Creator being booked",
    )
    date = models.DateField(help_text="Date of appointment")
    time = models.TimeField(help_text="Time of appointment")
    message = models.TextField(
        blank=True,
        help_text="Brief description of the project or request",
    )
    cancellation_reason = models.TextField(
        blank=True,
        null=True,
        help_text="Reason given for cancelling",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        help_text="Appointment status",
    )
    meeting_link = models.URLField(
        blank=True,
        null=True,
        help_text="Google Meet/Zoom link",
    )
    slot = models.OneToOneField(
        "bookings.AvailabilitySlot",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="appointment",
        help_text="The specific availability slot booked",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "-time"]
        verbose_name = "Appointment"
        verbose_name_plural = "Appointments"
        indexes = [
            models.Index(fields=["client", "-date"], name="appt_client_date_idx"),
            models.Index(fields=["creator", "-date"], name="appt_creator_date_idx"),
            models.Index(fields=["status", "-date"], name="appt_status_date_idx"),
            models.Index(fields=["creator", "status", "-date"], name="appt_adv_stat_date_idx"),
            models.Index(fields=["client", "status", "-date"], name="appt_cli_stat_date_idx"),
            models.Index(fields=["date", "time"], name="appt_datetime_idx"),
        ]

    def __str__(self):
        return f"Appointment: {self.client} with {self.creator} on {self.date}"

    @property
    def has_review(self):
        return hasattr(self, "review")

    @property
    def booked_event_type(self):
        if hasattr(self, "booking_hold") and self.booking_hold and self.booking_hold.event_type:
            return self.booking_hold.event_type
        return None

    @property
    def service_title(self):
        et = self.booked_event_type
        if et and et.name:
            return et.name
        return "Discovery Call"

    @property
    def duration_minutes(self):
        et = self.booked_event_type
        if et and et.duration_minutes:
            return et.duration_minutes
        return 30

    @property
    def amount_due(self):
        et = self.booked_event_type
        if et and et.price is not None:
            return et.price
        return self.creator.hourly_rate


class BookingEventType(models.Model):
    class LocationType(models.TextChoices):
        VIDEO = "VIDEO", "Video meeting"
        PHONE = "PHONE", "Phone call"
        IN_PERSON = "IN_PERSON", "In person"

    creator = models.ForeignKey(
        "profiles.CreatorProfile",
        on_delete=models.CASCADE,
        related_name="booking_event_types",
    )
    name = models.CharField(max_length=120, default="Discovery Call")
    slug = models.SlugField(max_length=140, default="discovery-call")
    description = models.TextField(blank=True)
    duration_minutes = models.PositiveSmallIntegerField(default=30)
    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    location_type = models.CharField(
        max_length=20,
        choices=LocationType.choices,
        default=LocationType.VIDEO,
    )
    location_label = models.CharField(max_length=120, default="Video Meeting (Jitsi)")
    buffer_before_minutes = models.PositiveSmallIntegerField(default=0)
    buffer_after_minutes = models.PositiveSmallIntegerField(default=0)
    minimum_notice_minutes = models.PositiveSmallIntegerField(default=60)
    booking_window_days = models.PositiveSmallIntegerField(default=30)
    daily_booking_limit = models.PositiveSmallIntegerField(default=5)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        unique_together = ("creator", "slug")

    def __str__(self):
        return f"{self.name} - {self.creator}"


class AvailabilityRule(models.Model):
    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Monday"
        TUESDAY = 1, "Tuesday"
        WEDNESDAY = 2, "Wednesday"
        THURSDAY = 3, "Thursday"
        FRIDAY = 4, "Friday"
        SATURDAY = 5, "Saturday"
        SUNDAY = 6, "Sunday"

    event_type = models.ForeignKey(
        BookingEventType,
        on_delete=models.CASCADE,
        related_name="availability_rules",
    )
    weekday = models.PositiveSmallIntegerField(choices=Weekday.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["weekday", "start_time"]
        indexes = [
            models.Index(fields=["event_type", "weekday"], name="booking_rule_day_idx"),
        ]

    def __str__(self):
        return f"{self.event_type} {self.get_weekday_display()} {self.start_time}-{self.end_time}"


class AvailabilityOverride(models.Model):
    event_type = models.ForeignKey(
        BookingEventType,
        on_delete=models.CASCADE,
        related_name="availability_overrides",
    )
    date = models.DateField()
    is_available = models.BooleanField(default=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    note = models.CharField(max_length=160, blank=True)

    class Meta:
        ordering = ["date", "start_time"]
        indexes = [
            models.Index(fields=["event_type", "date"], name="booking_override_day_idx"),
        ]

    def __str__(self):
        if not self.is_available:
            return f"{self.event_type} unavailable on {self.date}"
        return f"{self.event_type} override {self.date} {self.start_time}-{self.end_time}"


class BookingHold(models.Model):
    class Status(models.TextChoices):
        HELD = "HELD", "Held"
        BOOKED = "BOOKED", "Booked"
        EXPIRED = "EXPIRED", "Expired"
        RELEASED = "RELEASED", "Released"

    event_type = models.ForeignKey(
        BookingEventType,
        on_delete=models.CASCADE,
        related_name="booking_holds",
    )
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="booking_holds",
    )
    appointment = models.OneToOneField(
        "bookings.Appointment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="booking_hold",
    )
    token = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.HELD)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["event_type", "start_at", "status"], name="booking_hold_slot_idx"),
            models.Index(fields=["expires_at", "status"], name="booking_hold_expiry_idx"),
        ]

    @property
    def is_active(self):
        return self.status == self.Status.HELD and self.expires_at > timezone.now()

    def __str__(self):
        return f"{self.event_type} hold {self.start_at} ({self.status})"


# ===========================================================================
# DIGITAL MARKETPLACE DOMAIN ALIASES (AfroCraft)
# ===========================================================================
BookingSession = Appointment
CreatorSession = Appointment
