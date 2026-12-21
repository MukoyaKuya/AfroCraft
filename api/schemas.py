from datetime import date as Date
from datetime import datetime
from datetime import time as Time
from decimal import Decimal

from ninja import Field, Schema
from pydantic import model_validator


def _value(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


# ── Auth Schemas ──────────────────────────────────────────
class LoginInput(Schema):
    username_or_email: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class TokenOutput(Schema):
    token: str
    username: str
    role: str


class TokenPairOutput(Schema):
    """Returned on successful login — contains both tokens."""
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int  # seconds until access token expires
    username: str
    role: str


class TokenRefreshInput(Schema):
    """Request body for refreshing an access token."""
    refresh_token: str


class TokenRefreshOutput(Schema):
    """Returned when tokens are refreshed (full rotation)."""
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int  # seconds until new access token expires


class LogoutInput(Schema):
    """Request body for logout — revokes the access token."""
    access_token: str
    refresh_token: str | None = None


class LogoutOutput(Schema):
    """Returned on successful logout."""
    message: str = "Logged out successfully"


class UserProfileOutput(Schema):
    id: int
    username: str
    email: str
    first_name: str
    last_name: str
    role: str
    is_email_verified: bool
    is_identity_verified: bool


# ── Creator Schemas ────────────────────────────────────────
class CreatorListOutput(Schema):
    id: int
    name: str
    skill_category: str
    city: str
    rating: float
    review_count: int
    years_of_experience: int
    hourly_rate: int
    avatar_url: str | None = None
    is_verified: bool

    @staticmethod
    def resolve_name(obj):
        if isinstance(obj, dict):
            return obj.get("name", "")
        return obj.user.get_full_name() or obj.user.username

    @staticmethod
    def resolve_skill_category(obj):
        if isinstance(obj, dict):
            return obj.get("skill_category", "")
        return obj.get_skill_category_display()

    @staticmethod
    def resolve_city(obj):
        if isinstance(obj, dict):
            return obj.get("city", "")
        return obj.get_city_display()

    @staticmethod
    def resolve_avatar_url(obj):
        return _value(obj, "avatar_url")


class CreatorDetailOutput(Schema):
    id: int
    name: str
    username: str
    skill_category: str
    city: str
    rating: float
    review_count: int
    years_of_experience: int
    hourly_rate: int
    avatar_url: str | None = None
    is_verified: bool
    bio: str
    website_url: str | None = None
    linkedin_url: str | None = None
    languages: str
    education: str
    is_currently_sponsored: bool


# ── Booking Schemas ───────────────────────────────────────
class BookingInput(Schema):
    creator_id: int
    slot_key: str | None = None
    event_type_id: int | None = None
    date: Date | None = None
    time_slot: Time | None = None
    description: str

    @model_validator(mode="after")
    def _require_slot_or_date_time(self):
        if not self.slot_key and not (self.date and self.time_slot):
            raise ValueError("Provide slot_key, or provide both date and time_slot.")
        return self


class BookingSlotOutput(Schema):
    slot_key: str
    source: str
    date: str
    start: str
    end: str
    display_time: str


class BookingOutput(Schema):
    id: int
    client_name: str
    creator_name: str
    date: Date
    time: Time
    status: str
    description: str
    created_at: datetime

    @staticmethod
    def resolve_client_name(obj):
        if isinstance(obj, dict):
            return obj.get("client_name", "")
        return obj.client.get_full_name() or obj.client.username

    @staticmethod
    def resolve_creator_name(obj):
        if isinstance(obj, dict):
            return obj.get("creator_name", "")
        return obj.creator.user.get_full_name() or obj.creator.user.username

    @staticmethod
    def resolve_description(obj):
        if isinstance(obj, dict):
            return obj.get("description", "")
        return obj.message or ""


# ── Job Schemas ───────────────────────────────────────────
class JobInput(Schema):
    title: str
    description: str
    skill_category: str
    budget: int | None = None
    job_type: str = "CONSULTING"
    county: str = "NAIROBI"
    budget_type: str = "FIXED"
    budget_min: Decimal | None = None
    budget_max: Decimal | None = None
    deadline: Date | None = None
    urgency: bool = False


class JobOutput(Schema):
    id: int
    title: str
    description: str
    job_type: str
    skill_category: str
    county: str
    budget: int | None = None
    budget_type: str
    budget_min: str | None = None
    budget_max: str | None = None
    budget_display: str
    deadline: Date | None = None
    urgency: bool
    status: str
    client_name: str
    created_at: datetime

    @staticmethod
    def resolve_skill_category(obj):
        if isinstance(obj, dict):
            return obj.get("skill_category", "")
        return obj.get_skill_category_display()

    @staticmethod
    def resolve_county(obj):
        if isinstance(obj, dict):
            return obj.get("county", "")
        return obj.get_county_display()

    @staticmethod
    def resolve_budget(obj):
        amount = (
            _value(obj, "budget")
            if isinstance(obj, dict)
            else _value(obj, "budget_max") or _value(obj, "budget_min")
        )
        return int(amount) if amount is not None else None

    @staticmethod
    def resolve_budget_min(obj):
        amount = _value(obj, "budget_min")
        return f"{amount:.2f}" if amount is not None and not isinstance(amount, str) else amount

    @staticmethod
    def resolve_budget_max(obj):
        amount = _value(obj, "budget_max")
        return f"{amount:.2f}" if amount is not None and not isinstance(amount, str) else amount

    @staticmethod
    def resolve_budget_display(obj):
        return _value(obj, "budget_display", "")

    @staticmethod
    def resolve_client_name(obj):
        if isinstance(obj, dict):
            return obj.get("client_name", "")
        return obj.client.get_full_name() or obj.client.username

    @staticmethod
    def resolve_deadline(obj):
        return _value(obj, "deadline")

    @staticmethod
    def resolve_job_type(obj):
        return _value(obj, "job_type", "")


# ── Message Schemas ───────────────────────────────────────
class MessageInput(Schema):
    recipient_id: int
    content: str


class MessageOutput(Schema):
    id: int
    sender_id: int
    sender_name: str
    recipient_id: int
    content: str
    created_at: datetime
    is_read: bool

    @staticmethod
    def resolve_sender_name(obj):
        return obj.sender.get_full_name() or obj.sender.username


# ── Community Schemas ─────────────────────────────────────
class QuestionListOutput(Schema):
    id: int
    title: str
    author_name: str
    skill_category: str | None = None
    created_at: datetime
    answers_count: int
    views_count: int

    @staticmethod
    def resolve_author_name(obj):
        return obj.author.get_full_name() or obj.author.username

    @staticmethod
    def resolve_skill_category(obj):
        return obj.get_skill_category_display() if obj.skill_category else None

    @staticmethod
    def resolve_answers_count(obj):
        return obj.answer_count

    @staticmethod
    def resolve_views_count(obj):
        return obj.views


class QuestionDetailOutput(Schema):
    id: int
    title: str
    content: str
    author_name: str
    skill_category: str | None = None
    created_at: datetime
    answers_count: int
    views_count: int


# ── AI Assistant Schemas ──────────────────────────────────
class AIChatInput(Schema):
    message: str
    session_id: str | None = None


class AIChatDispatchOutput(Schema):
    """Returned immediately when the AI response is dispatched to Celery.

    During load-testing (``LOAD_TEST_AI_MOCK = True``) the ``message``,
    ``category``, and ``is_in_scope`` fields are also populated so that existing
    tests continue to work without a Celery worker.
    """
    session_id: str
    status: str = "PROCESSING"
    message: str | None = None
    category: str | None = None
    is_in_scope: bool | None = None


class AIChatStatusOutput(Schema):
    """Returned by the polling endpoint once the AI response is ready."""
    status: str
    session_id: str | None = None
    message: str = ""
    category: str | None = None
    is_in_scope: bool = True





# ── Notification Schemas ──────────────────────────────────
class NotificationOutput(Schema):
    id: int
    title: str
    message: str
    link: str | None = None
    is_read: bool
    created_at: datetime
