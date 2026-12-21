from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from django.core.cache import cache
from django.db.models import Case, Count, IntegerField, Q, QuerySet, Sum, Value, When

from users.models import User

if TYPE_CHECKING:
    from profiles.models import CreatorProfile

# Cache version key shared by directory view and invalidation signal.
# Incremented whenever a CreatorProfile is created/updated/deleted so that
# the template fragment cache (``creator_dir:grid:*``) is atomically invalidated.
DIRECTORY_CACHE_VERSION_KEY = "creator_dir:cache_version"

# Cache version key for the agencies directory page.
# Incremented whenever a Agency is created/updated/deleted.
AGENCY_CACHE_VERSION_KEY = "agency:cache_version"

# Cache key for the service discovery counts (used on the services landing page).
# Deleted when any CreatorProfile changes so the next request recomputes.
SERVICE_DISCOVERY_COUNTS_CACHE_KEY = "profiles:service_discovery_counts"

CREATOR_DIRECTORY_SORTS = {"experience", "price_low", "price_high", "rating"}


@dataclass(frozen=True)
class CreatorDirectoryFilters:
    search_query: str = ""
    city_filters: tuple[str, ...] = ()
    skill_category_filters: tuple[str, ...] = ()
    sort_by: str = "rating"
    min_price: int | None = None
    max_price: int | None = None
    min_experience: int | None = None


def _safe_int(value: Any) -> int | None:
    try:
        return int(value) if value else None
    except (TypeError, ValueError):
        return None


def parse_creator_directory_filters(get_data: Any) -> CreatorDirectoryFilters:
    sort_by = get_data.get("sort", "rating")
    if sort_by not in CREATOR_DIRECTORY_SORTS:
        sort_by = "rating"

    return CreatorDirectoryFilters(
        search_query=get_data.get("search", "").strip()[:200],
        city_filters=tuple(value for value in get_data.getlist("city") if value),
        skill_category_filters=tuple(value for value in get_data.getlist("skill_category") if value),
        sort_by=sort_by,
        min_price=_safe_int(get_data.get("min_price")),
        max_price=_safe_int(get_data.get("max_price")),
        min_experience=_safe_int(get_data.get("min_experience")),
    )


def get_creator_directory_queryset(filters: CreatorDirectoryFilters, *, now) -> QuerySet[CreatorProfile]:
    from profiles.models import CreatorProfile

    creators = (
        CreatorProfile.objects.select_related("user")
        .filter(
            user__is_active=True,
            user__role=User.Role.CREATOR,
        )
        .annotate(
            is_active_sponsor=Case(
                When(is_sponsored=True, sponsorship_expiry__gt=now, then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            ),
        )
    )

    if filters.search_query:
        creators = creators.filter(
            Q(user__first_name__icontains=filters.search_query)
            | Q(user__last_name__icontains=filters.search_query)
            | Q(bio__icontains=filters.search_query)
            | Q(skill_category__icontains=filters.search_query)
            | Q(city__icontains=filters.search_query),
        )

    if filters.city_filters:
        creators = creators.filter(city__in=filters.city_filters)

    if filters.skill_category_filters:
        creators = creators.filter(skill_category__in=filters.skill_category_filters)

    if filters.min_price:
        creators = creators.filter(hourly_rate__gte=filters.min_price)
    if filters.max_price:
        creators = creators.filter(hourly_rate__lte=filters.max_price)
    if filters.min_experience:
        creators = creators.filter(years_of_experience__gte=filters.min_experience)

    if filters.sort_by == "experience":
        creators = creators.order_by("-is_active_sponsor", "-years_of_experience")
    elif filters.sort_by == "price_low":
        creators = creators.order_by("-is_active_sponsor", "hourly_rate")
    elif filters.sort_by == "price_high":
        creators = creators.order_by("-is_active_sponsor", "-hourly_rate")
    else:
        creators = creators.order_by("-is_active_sponsor", "-rating", "-review_count")

    return creators.filter(user__role=User.Role.CREATOR)


def get_saved_creator_ids(user) -> list[int]:
    if not user.is_authenticated:
        return []
    from profiles.models import SavedCreator

    return list(SavedCreator.objects.filter(client=user).values_list("creator_id", flat=True))


def get_service_discovery_counts() -> dict[str, int]:
    from profiles.models import CreatorProfile

    cache_key = "profiles:service_discovery_counts"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    verified_creators = CreatorProfile.objects.filter(is_verified=True, user__role=User.Role.CREATOR)
    practice_counts = dict(
        verified_creators.values("skill_category").annotate(count=Count("id")).values_list("skill_category", "count"),
    )

    result = {"all": verified_creators.count()}
    result.update({value: practice_counts.get(value, 0) for value in CreatorProfile.Skill.values})
    cache.set(cache_key, result, 300)
    return result


def calculate_creator_rating(creator_profile: CreatorProfile) -> tuple[float, int]:
    """
    Calculate creator's rating from reviews using weighted average.
    
    Returns (rating, review_count) tuple.
    """
    from django.db.models import Avg
    
    # Appointment Reviews
    ppt_stats = creator_profile.creator_appointments.filter(review__isnull=False).aggregate(
        avg=Avg('review__rating'),
        count=Count('id')
    )

    # Job Reviews
    job_stats = creator_profile.user.assigned_jobs.filter(review__isnull=False).aggregate(
        avg=Avg('review__rating'),
        count=Count('id')
    )

    # Client Recommendations
    rec_stats = creator_profile.client_recommendations.aggregate(
        avg=Avg('rating'),
        count=Count('id')
    )

    count1 = ppt_stats.get('count', 0) or 0
    avg1 = ppt_stats.get('avg', 0.0) or 0.0

    count2 = job_stats.get('count', 0) or 0
    avg2 = job_stats.get('avg', 0.0) or 0.0

    count3 = rec_stats.get('count', 0) or 0
    avg3 = rec_stats.get('avg', 0.0) or 0.0

    total_count = count1 + count2 + count3

    if total_count > 0:
        total_sum = (avg1 * count1) + (avg2 * count2) + (avg3 * count3)
        rating = round(total_sum / total_count, 1)
    else:
        # Base rating of 2.0 with small boosts for experience
        base_rating = 2.0

        # Boost for experience (up to +0.5 for 10+ years)
        experience_boost = min(creator_profile.years_of_experience * 0.05, 0.5)

        # Boost for completed jobs (up to +0.3 for 10+ jobs)
        jobs_count = creator_profile.user.assigned_jobs.filter(status='COMPLETED').count()
        jobs_boost = min(jobs_count * 0.03, 0.3)

        # Boost for self-reported completed projects (up to +0.2 for 10+ projects)
        projects_boost = min(creator_profile.projects_completed * 0.02, 0.2)

        rating = round(base_rating + experience_boost + jobs_boost + projects_boost, 1)
        rating = min(rating, 5.0)  # Cap at 5.0

    return rating, total_count


def calculate_creator_earnings(creator_profile: CreatorProfile) -> dict:
    """
    Calculate creator's total revenue, platform fees, and available balance.
    
    Returns a dictionary with:
    - total_revenue
    - platform_fees
    - net_earnings
    - total_withdrawn
    - balance
    """
    from django.conf import settings as django_settings

    from jobs.models import JobMilestone
    
    # 1. Total Revenue (Completed Payments + Released Job Milestones)
    result = creator_profile.creator_appointments.filter(
        payment__status='COMPLETED'
    ).aggregate(total=Sum('payment__amount'))
    appointment_revenue = result.get('total') or Decimal('0.00')

    milestone_result = JobMilestone.objects.filter(
        job__assigned_to=creator_profile.user,
        status=JobMilestone.Status.RELEASED
    ).aggregate(total=Sum('amount'))
    milestone_revenue = milestone_result.get('total') or Decimal('0.00')

    total_revenue = appointment_revenue + milestone_revenue

    # 2. Platform Fees
    commission_rate = getattr(django_settings, 'PLATFORM_COMMISSION_RATE', 0.07)
    platform_fees = total_revenue * Decimal(str(commission_rate))

    # 3. Net Earnings
    net_earnings = total_revenue - platform_fees

    # 4. Total Withdrawn
    # Note: 'payouts' is the related_name from Payout model
    withdrawn_result = creator_profile.payouts.exclude(status='REJECTED').aggregate(total=Sum('amount'))
    total_withdrawn = withdrawn_result.get('total') or Decimal('0.00')

    # 5. Balance
    balance = net_earnings - total_withdrawn

    return {
        'total_revenue': total_revenue,
        'platform_fees': platform_fees,
        'net_earnings': net_earnings,
        'total_withdrawn': total_withdrawn,
        'balance': balance
    }

