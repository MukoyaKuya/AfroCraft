import json
import logging
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.shortcuts import redirect, render
from django.utils import timezone

from bookings.models import Appointment
from community.models import Answer, Question
from profiles.models import CreatorProfile, ProfileView, SavedCreator
from profiles.views.utils import _get_request_id

logger = logging.getLogger(__name__)


def _profile_completion(profile):
    """Completion % for a creator profile, with the missing field labels."""
    checks = [
        ("Profile photo", bool(profile.profile_image)),
        ("Bio", bool((profile.bio or "").strip())),
        ("City", bool((profile.city or "").strip())),
        ("Practice area", bool(profile.skill_category)),
        ("Years of experience", bool(profile.years_of_experience)),
        ("Phone number", bool((profile.phone or "").strip())),
        ("Education", bool((profile.education or "").strip())),
        ("Languages", bool((profile.languages or "").strip())),
    ]
    done = sum(1 for _, ok in checks if ok)
    return {
        "pct": int(done / len(checks) * 100),
        "done": done,
        "total": len(checks),
        "missing": [label for label, ok in checks if not ok],
    }


@login_required
def dashboard_view(request):
    """User dashboard with profile and activity."""
    user = request.user
    logger.info(
        "Dashboard view user=%s role=%s request_id=%s",
        user.username, user.role, _get_request_id(request),
    )
    context = {'user': user}

    context['questions'] = Question.objects.filter(author=user).annotate(
        answers_total=Count('answers')
    ).order_by('-created_at')[:5]

    context['answers'] = Answer.objects.filter(author=user).select_related('question').order_by('-created_at')[:5]

    if user.is_creator:
        try:
            context['creator_profile'] = user.creator_profile
            context['articles'] = user.creator_profile.articles.all()[:5]
            context['profile_completion'] = _profile_completion(user.creator_profile)
        except CreatorProfile.DoesNotExist:
            context['creator_profile'] = None

    return render(request, 'dashboard/index.html', context)


@login_required
def creator_analytics_view(request):
    """Creator analytics dashboard."""
    user = request.user

    if not user.is_creator:
        return redirect('dashboard')

    try:
        profile = user.creator_profile
    except CreatorProfile.DoesNotExist:
        return redirect('creator_profile_setup')

    try:
        days = int(request.GET.get('days', 30))
    except (TypeError, ValueError):
        days = 30
    if days not in (7, 30, 90):
        days = 30

    end_date = timezone.now()
    start_date = end_date - timedelta(days=days)

    period_views = ProfileView.objects.filter(
        creator=profile,
        viewed_at__gte=start_date,
    ).count()

    daily_views = (
        ProfileView.objects.filter(
            creator=profile,
            viewed_at__gte=start_date,
        )
        .annotate(day=TruncDate('viewed_at'))
        .values('day')
        .annotate(count=Count('id'))
        .order_by('day')
    )
    views_by_day = {item['day']: item['count'] for item in daily_views}

    views_labels = []
    views_counts = []
    current_day = start_date.date()
    while current_day <= end_date.date():
        views_labels.append(current_day.strftime('%b %d'))
        views_counts.append(views_by_day.get(current_day, 0))
        current_day += timedelta(days=1)

    # Bookings created in period (reflects "someone booked me")
    period_appointments = Appointment.objects.filter(
        creator=profile,
        created_at__gte=start_date,
    )
    total_appointments = period_appointments.count()

    status_order = [
        Appointment.Status.PENDING,
        Appointment.Status.CONFIRMED,
        Appointment.Status.COMPLETED,
        Appointment.Status.CANCELLED,
    ]
    status_counts = {
        status: period_appointments.filter(status=status).count()
        for status in status_order
    }

    daily_bookings = (
        period_appointments.annotate(day=TruncDate('created_at'))
        .values('day')
        .annotate(count=Count('id'))
        .order_by('day')
    )
    bookings_by_day = {item['day']: item['count'] for item in daily_bookings}
    booking_labels = []
    booking_counts = []
    current_day = start_date.date()
    while current_day <= end_date.date():
        booking_labels.append(current_day.strftime('%b %d'))
        booking_counts.append(bookings_by_day.get(current_day, 0))
        current_day += timedelta(days=1)

    conversion_rate = 0.0
    if period_views > 0:
        conversion_rate = round((total_appointments / period_views) * 100, 1)

    total_saves = SavedCreator.objects.filter(creator=profile).count()

    context = {
        'profile': profile,
        'days': days,
        'total_views': period_views,
        'recent_views': period_views,
        'total_appointments': total_appointments,
        'conversion_rate': conversion_rate,
        'total_saves': total_saves,
        'views_dates': json.dumps(views_labels),
        'views_counts': json.dumps(views_counts),
        'booking_dates': json.dumps(booking_labels),
        'booking_counts': json.dumps(booking_counts),
        'status_labels': json.dumps([Appointment.Status(s).label for s in status_order]),
        'status_data': json.dumps([status_counts[s] for s in status_order]),
    }
    return render(request, 'dashboard/analytics.html', context)
