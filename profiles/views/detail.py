import logging
from itertools import chain
from operator import attrgetter

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import DatabaseError, OperationalError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from bookings.models import Appointment
from jobs.models import JobReview
from profiles.models import ClientRecommendation, CreatorProfile, ProfileView, Review
from profiles.views.utils import _get_request_id
from users.models import User

logger = logging.getLogger(__name__)


@login_required
def public_profile_view(request, username):
    """
    Public profile routing view.
    Redirects to verified creator profile if exists, else shows basic public profile.
    """
    logger.info(
        "Public profile view username=%s user=%s request_id=%s",
        username,
        request.user.username if request.user.is_authenticated else "anonymous",
        _get_request_id(request),
    )
    target_user = get_object_or_404(User, username=username)

    if target_user.role == User.Role.CREATOR:
        try:
             if hasattr(target_user, 'creator_profile'):
                 return redirect('creator_detail', pk=target_user.creator_profile.pk)
        except CreatorProfile.DoesNotExist:
            pass

    context = {'profile_user': target_user}
    return render(request, 'dashboard/public_profile.html', context)


def get_user_card_view(request, username):
    """
    Returns a small HTML card for user hover preview.
    """
    target_user = get_object_or_404(User, username=username)
    profile = None
    if hasattr(target_user, 'creator_profile'):
        profile = target_user.creator_profile

    context = {
        'card_user': target_user,
        'card_profile': profile
    }
    return render(request, 'skillhub/partials/user_card.html', context)


@login_required
def creator_detail_view(request, pk):
    """
    Individual creator profile page.
    """
    logger.info(
        "Creator detail view pk=%s user=%s request_id=%s",
        pk,
        request.user.username if request.user.is_authenticated else "anonymous",
        _get_request_id(request),
    )
    try:
        creator = get_object_or_404(CreatorProfile.objects.select_related('user'), pk=pk)

        # Get creator's articles with error handling
        try:
            articles = creator.articles.all()[:5]
        except Exception as e:
            logger.warning(f"Failed to fetch articles for creator {pk}: {e}")
            articles = []

        # Get creator's answers (from user, not profile) with error handling
        try:
            answers = creator.user.answers.select_related('question')[:5]
        except Exception as e:
            logger.warning(f"Failed to fetch answers for creator {pk}: {e}")
            answers = []

        # Record view (non-critical, don't break page if this fails)
        try:
            if request.user != creator.user:
                # Get client IP
                x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
                ip = x_forwarded_for.split(',')[0] if x_forwarded_for else request.META.get('REMOTE_ADDR')

                ProfileView.objects.create(
                    creator=creator,
                    viewer=request.user if request.user.is_authenticated else None,
                    ip_address=ip
                )
        except Exception as e:
            logger.warning(f"Failed to record profile view for creator {pk}: {e}")

        # Get active bookings count with error handling
        try:
            active_booking_count = Appointment.objects.filter(
                creator=creator,
                status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED]
            ).count()
        except Exception as e:
            logger.warning(f"Failed to fetch booking count for creator {pk}: {e}")
            active_booking_count = 0

        # Get reviews (Appointments + Jobs + Client Recommendations) with error handling
        try:
            ppt_reviews = Review.objects.filter(appointment__creator=creator).select_related('appointment__client')
            job_reviews = JobReview.objects.filter(job__assigned_to=creator.user).select_related('job__client')
            client_recs = ClientRecommendation.objects.filter(creator=creator).select_related('client')

            all_reviews = sorted(
                chain(ppt_reviews, job_reviews, client_recs),
                key=attrgetter('created_at'),
                reverse=True
            )
        except Exception as e:
            logger.warning(f"Failed to fetch reviews for creator {pk}: {e}")
            all_reviews = []

        actual_review_count = len(all_reviews)
        if creator.review_count != actual_review_count:
            CreatorProfile.objects.filter(pk=creator.pk).update(review_count=actual_review_count)
            creator.review_count = actual_review_count

        # Check if current user already left a recommendation
        user_has_recommendation = False
        if request.user.is_authenticated and hasattr(request.user, 'role') and request.user.role == 'CLIENT':
            user_has_recommendation = ClientRecommendation.objects.filter(
                creator=creator, client=request.user
            ).exists()

        context = {
            'creator': creator,
            'reviews': all_reviews,
            'review_count': actual_review_count,
            'articles': articles,
            'answers': answers,
            'active_booking_count': active_booking_count,
            'is_fully_booked': active_booking_count >= 5,
            'user_has_recommendation': user_has_recommendation,
        }
        return render(request, 'creators/detail.html', context)

    except (DatabaseError, OperationalError) as e:
        logger.error(f"Database error in creator_detail_view for pk={pk}: {e}", exc_info=True)
        messages.error(request, "Unable to load this creator's profile. Please try again later.")
        return redirect('creators_directory')

    except Http404:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in creator_detail_view for pk={pk}: {str(e)}", exc_info=True)
        messages.error(request, "Something went wrong loading this profile. Please try again.")
        return redirect('creators_directory')


@login_required
def submit_recommendation_view(request, pk):
    """
    Submit a client recommendation for a creator.
    Only authenticated clients can submit, one per creator.
    """
    creator = get_object_or_404(CreatorProfile, pk=pk)

    if request.user == creator.user:
        messages.error(request, "You cannot recommend yourself.")
        return redirect('creator_detail', pk=pk)

    if not hasattr(request.user, 'role') or request.user.role != 'CLIENT':
        messages.error(request, "Only clients can leave recommendations.")
        return redirect('creator_detail', pk=pk)

    if ClientRecommendation.objects.filter(creator=creator, client=request.user).exists():
        messages.info(request, "You have already submitted a recommendation for this creator.")
        return redirect('creator_detail', pk=pk)

    if request.method == 'POST':
        try:
            rating = int(request.POST.get('rating', 0))
            comment = request.POST.get('comment', '').strip()

            if not (1 <= rating <= 5):
                messages.error(request, "Please select a rating between 1 and 5 stars.")
                return redirect('creator_detail', pk=pk)

            if not comment:
                messages.error(request, "Please write a recommendation description.")
                return redirect('creator_detail', pk=pk)

            if len(comment) > 2000:
                messages.error(request, "Recommendation is too long (max 2000 characters).")
                return redirect('creator_detail', pk=pk)

            ClientRecommendation.objects.create(
                creator=creator,
                client=request.user,
                rating=rating,
                comment=comment,
            )

            # Recalculate creator rating
            creator.recalculate_rating()
            creator.save(update_fields=['rating', 'review_count'])

            messages.success(request, "Your recommendation has been submitted. Thank you!")
        except (ValueError, TypeError):
            messages.error(request, "Invalid rating value.")
        except Exception as e:
            logger.error(f"Error submitting recommendation for creator {pk}: {e}", exc_info=True)
            messages.error(request, "Something went wrong. Please try again.")

    return redirect('creator_detail', pk=pk)
