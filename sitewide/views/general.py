import logging

from django.core.cache import cache
from django.shortcuts import redirect, render
from django.utils.cache import add_never_cache_headers

from profiles.models import CreatorProfile, Testimonial
from users.models import User

logger = logging.getLogger(__name__)


def _get_request_id(request) -> str | None:
    return getattr(request, "request_id", None)


def home_view(request):
    """
    Public marketing home for guests/clients; creators go to dashboard.

    Do not use @cache_page here: the navbar is personalized, and a shared page
    cache (especially with mis-ordered @vary_on_cookie) can serve one user's
    homepage HTML to another. Expensive aggregates use the low-level cache below.
    """
    logger.info(
        "Home page view user=%s role=%s request_id=%s",
        request.user.username if request.user.is_authenticated else "anonymous",
        request.user.role if request.user.is_authenticated else "-",
        _get_request_id(request),
    )

    if request.user.is_authenticated and request.user.role == User.Role.CREATOR:
        return redirect('dashboard')

    # Cache the expensive aggregated queries
    cache_key_home = "home:creator_count"
    creator_count = cache.get(cache_key_home)
    if creator_count is None:
        creator_count = CreatorProfile.objects.count()
        cache.set(cache_key_home, creator_count, 300)

    cache_key_featured = "home:featured_creators"
    featured_creators = cache.get(cache_key_featured)
    if featured_creators is None:
        featured_creators = list(CreatorProfile.objects.filter(is_verified=True, is_featured=True).order_by('-rating')[:3])
        cache.set(cache_key_featured, featured_creators, 300)

    cache_key_testimonials = "home:featured_testimonials"
    featured_testimonials = cache.get(cache_key_testimonials)
    if featured_testimonials is None:
        featured_testimonials = list(Testimonial.objects.filter(
            is_approved=True,
            is_featured=True
        ).order_by('display_order', '-created_at')[:6])
        cache.set(cache_key_testimonials, featured_testimonials, 300)

    response = render(request, 'home.html', {
        'featured_creators': featured_creators,
        'skill_categories': CreatorProfile.Skill.choices,
        'marketplace_categories': (
            'Web & Software',
            'Design & Creative',
            'Writing & Translation',
            'Digital Marketing',
            'Video & Animation',
            'Data & AI',
        ),
        'featured_testimonials': featured_testimonials,
        'testimonials': featured_testimonials,
        'creator_count': creator_count,
    })
    if request.user.is_authenticated:
        add_never_cache_headers(response)
    return response
