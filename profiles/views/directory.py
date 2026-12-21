import hashlib
import json
import logging

from django.contrib import messages
from django.core.cache import cache
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.db import DatabaseError, OperationalError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from profiles.models import Agency, CreatorProfile
from profiles.selectors import (
    AGENCY_CACHE_VERSION_KEY,
    DIRECTORY_CACHE_VERSION_KEY,
    get_creator_directory_queryset,
    get_saved_creator_ids,
    get_service_discovery_counts,
    parse_creator_directory_filters,
)
from profiles.views.utils import _get_request_id

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# Service Discovery
# ═══════════════════════════════════════════════════════════════════════════════

def services_view(request):
    """
    Service-first discovery page.
    Sends users into the existing creator directory with service and county filters.
    """
    logger.info(
        "Services page view user=%s request_id=%s",
        request.user.username if request.user.is_authenticated else "anonymous",
        _get_request_id(request),
    )
    featured_service_values = [
        CreatorProfile.Skill.WEB_DEV,
        CreatorProfile.Skill.UI_UX,
        CreatorProfile.Skill.GRAPHIC_DESIGN,
        CreatorProfile.Skill.CONTENT_WRITING,
        CreatorProfile.Skill.DIGITAL_MARKETING,
        CreatorProfile.Skill.VIDEO_ANIMATION,
        CreatorProfile.Skill.AI_DATA,
        CreatorProfile.Skill.AUDIO_MUSIC,
        CreatorProfile.Skill.BUSINESS_CONSULTING,
        CreatorProfile.Skill.COMMERCIAL,
        CreatorProfile.Skill.VIRTUAL_ASSISTANCE,
        CreatorProfile.Skill.CYBERSECURITY,
    ]
    area_labels = dict(CreatorProfile.Skill.choices)
    service_notes = {
        CreatorProfile.Skill.WEB_DEV: "Full-stack websites, mobile applications, APIs, and custom software systems.",
        CreatorProfile.Skill.UI_UX: "User experience research, wireframing, design systems, and Figma prototypes.",
        CreatorProfile.Skill.GRAPHIC_DESIGN: "Distinctive logos, typography, complete brand books, and marketing collateral.",
        CreatorProfile.Skill.CONTENT_WRITING: "High-converting SEO website copy, technical articles, and multilingual content.",
        CreatorProfile.Skill.DIGITAL_MARKETING: "Targeted social media management, paid campaigns, and SEO technical audits.",
        CreatorProfile.Skill.VIDEO_ANIMATION: "Professional video editing, dynamic motion graphics, and explainer videos.",
        CreatorProfile.Skill.AI_DATA: "Machine learning models, generative AI integrations, and analytics dashboards.",
        CreatorProfile.Skill.AUDIO_MUSIC: "Voiceover artists, podcast editing, audio mixing, mastering, and sound design.",
        CreatorProfile.Skill.BUSINESS_CONSULTING: "Growth strategy, product management, market research, and advisory.",
        CreatorProfile.Skill.COMMERCIAL: "Shopify stores, M-Pesa payment integrations, and e-commerce optimization.",
        CreatorProfile.Skill.VIRTUAL_ASSISTANCE: "Executive assistance, project coordination, and business operations.",
        CreatorProfile.Skill.CYBERSECURITY: "Cloud architecture, DevOps pipelines, security audits, and infrastructure.",
    }
    featured_services = [
        {
            "value": value,
            "label": area_labels.get(value, value),
            "note": service_notes.get(value, "Find a verified professional for this digital service."),
        }
        for value in featured_service_values
    ]

    return render(request, 'services/index.html', {
        'skill_categories': CreatorProfile.Skill.choices,
        'counties': CreatorProfile.County.choices,
        'featured_services': featured_services,
        'counts': get_service_discovery_counts(),
    })


# ═══════════════════════════════════════════════════════════════════════════════
# Cache key helpers
# ═══════════════════════════════════════════════════════════════════════════════


def _get_cache_version(key: str):
    """Return (creating if needed) an integer version counter for *key*.

    Incremented by the corresponding signal handler whenever the
    underlying data changes, so all cached fragments that include this
    version are atomically invalidated.
    """
    version = cache.get(key)
    if version is None:
        version = 1
        cache.set(key, version, timeout=None)
    return version


def _get_directory_cache_version():
    return _get_cache_version(DIRECTORY_CACHE_VERSION_KEY)


def _get_agency_cache_version():
    return _get_cache_version(AGENCY_CACHE_VERSION_KEY)


def _compute_agency_cache_key(get_data) -> str | None:
    """
    Build a deterministic cache key for the agencies card grid fragment.

    All filter/sort parameters are included plus the cache version so
    that entries become stale atomically when any ``Agency`` changes.
    """
    key_data = {
        "q": get_data.get("q", ""),
        "location": get_data.get("location", ""),
        "skill_category": get_data.get("skill_category", ""),
        "size": get_data.get("size", ""),
        "rating": get_data.get("rating", ""),
        "verified_only": get_data.get("verified_only", ""),
        "sort": get_data.get("sort", "Most Recommended"),
        "v": _get_agency_cache_version(),
    }
    raw = json.dumps(key_data, sort_keys=True)
    return f"agency:grid:{hashlib.md5(raw.encode()).hexdigest()}"


def _compute_directory_cache_key(*, request, page_number, saved_creator_ids):
    """
    Build a deterministic cache key for the creator card grid fragment.

    Includes all filter/sort/page parameters, a cache version (bumped
    when any ``CreatorProfile`` changes), and user-specific state so each
    unique view (or group of anonymous views) gets its own cache entry.
    """
    key_data = {
        "search": request.GET.get("search", ""),
        "cities": sorted(request.GET.getlist("city")),
        "areas": sorted(request.GET.getlist("skill_category")),
        "sort": request.GET.get("sort", "rating"),
        "page": str(page_number or "1"),
        "type": request.GET.get("type", ""),
        "min_price": request.GET.get("min_price", ""),
        "max_price": request.GET.get("max_price", ""),
        "min_experience": request.GET.get("min_experience", ""),
    }
    # User-specific component so cached HTML reflects correct save-button state.
    # Anonymous users all share the same entry; each client gets a personalised
    # entry keyed by a hash of their saved-creator set.
    if request.user.is_authenticated and request.user.role == "CLIENT":
        ids_hash = hashlib.md5(str(sorted(saved_creator_ids)).encode()).hexdigest()
        key_data["user"] = f"client-{ids_hash}"
    else:
        key_data["user"] = "anon"

    # Bump version in the cache key so that when any CreatorProfile changes,
    # all cached fragments become stale atomically.
    key_data["v"] = _get_directory_cache_version()

    raw = json.dumps(key_data, sort_keys=True)
    return f"creator_dir:grid:{hashlib.md5(raw.encode()).hexdigest()}"


# ═══════════════════════════════════════════════════════════════════════════════
# Creator Directory
# ═══════════════════════════════════════════════════════════════════════════════

def creator_directory_view(request):
    """
    Creator directory with search and filter functionality.
    Publicly accessible. Creators are redirected to their dashboard.
    """
    request_id = _get_request_id(request)
    logger.info(
        "Creator directory view user=%s search=%s city=%s area=%s request_id=%s",
        request.user.username if request.user.is_authenticated else "anonymous",
        request.GET.get('search', '')[:100],
        request.GET.get('city', ''),
        request.GET.get('skill_category', ''),
        request_id,
    )
    # Restrict access to clients only (redirect Creators)
    if request.user.is_authenticated and request.user.is_creator:
        messages.info(request, "The creator directory is only accessible to clients.")
        return redirect('dashboard')

    # Initialize context with defaults for error fallback
    context = {
        'creators': [],
        'cities': CreatorProfile.County.choices,
        'skill_categories': CreatorProfile.Skill.choices,
        'selected_cities': [],
        'selected_skill_categories': [],
        'search_query': '',
        'sort_by': 'rating',
        'min_price': None,
        'max_price': None,
        'min_experience': None,
        'saved_creator_ids': [],
        'query_params': '',
        'error_message': None,
    }

    try:
        filters = parse_creator_directory_filters(request.GET)
        creators = get_creator_directory_queryset(filters, now=timezone.now())

        # Pagination with error handling
        paginator = Paginator(creators, 48)
        page_number = request.GET.get('page')

        try:
            page_obj = paginator.get_page(page_number)
        except (EmptyPage, PageNotAnInteger):
            page_obj = paginator.get_page(1)

        # Maintain query params for pagination
        query_params = request.GET.copy()
        if 'page' in query_params:
            del query_params['page']
        encoded_params = query_params.urlencode()

        try:
            saved_creator_ids = get_saved_creator_ids(request.user)
        except Exception as e:
            saved_creator_ids = []
            logger.warning(f"Failed to fetch saved creators for user {request.user.id}: {e}")

        # Compute cache key for the template fragment (card grid + pagination).
        # Use page_obj.number so invalid/out-of-range page numbers are
        # normalised to the actual resolved page, avoiding key fragmentation.
        directory_cache_key = _compute_directory_cache_key(
            request=request,
            page_number=str(page_obj.number),
            saved_creator_ids=saved_creator_ids,
        )

        # Update context with successful data
        context.update({
            'creators': page_obj,
            'selected_cities': list(filters.city_filters),
            'selected_skill_categories': list(filters.skill_category_filters),
            'search_query': filters.search_query,
            'sort_by': filters.sort_by,
            'min_price': filters.min_price,
            'max_price': filters.max_price,
            'min_experience': filters.min_experience,
            'saved_creator_ids': saved_creator_ids,
            'query_params': encoded_params,
            'directory_cache_key': directory_cache_key,
        })

    except (DatabaseError, OperationalError) as e:
        # Log database errors and show user-friendly message
        logger.error(f"Database error in creator_directory_view: {e}", exc_info=True)
        context['error_message'] = "We're experiencing temporary issues loading the creator directory. Please try again in a moment."
        context['directory_cache_key'] = f"error-{timezone.now().timestamp()}"  # Unique key — never served from cache
        messages.error(request, "Unable to load creators. Please refresh the page or try again later.")

    except Exception as e:
        # Catch-all for unexpected errors
        logger.error(f"Unexpected error in creator_directory_view: {e}", exc_info=True)
        context['error_message'] = "An unexpected error occurred. Our team has been notified."
        context['directory_cache_key'] = f"error-{timezone.now().timestamp()}"  # Unique key — never served from cache
        messages.error(request, "Something went wrong. Please try again.")

    return render(request, 'creators/directory.html', context)


# ═══════════════════════════════════════════════════════════════════════════════
# Agencies Directory & Listings
# ═══════════════════════════════════════════════════════════════════════════════

AGENCY_SKILL_CATEGORIES = [
    {
        'label': 'Web & App Development',
        'query': 'Web',
        'color': 'orange',
        'icon_path': 'M10 6V5a2 2 0 114 0v1m-9 4h14M5 10v9h14v-9',
    },
    {
        'label': 'UI/UX & Product Design',
        'query': 'UI/UX',
        'color': 'purple',
        'icon_path': 'M14 10l7-7M5 19l5-5m0 0l4 4m-4-4l-4-4m9 9l4-4M9 5l10 10',
    },
    {
        'label': 'Graphic & Brand Identity',
        'query': 'Graphic',
        'color': 'emerald',
        'icon_path': 'M3 12l9-8 9 8m-2 0v8H5v-8',
    },
    {
        'label': 'Digital Marketing & SEO',
        'query': 'Marketing',
        'color': 'amber',
        'icon_path': 'M17 20h5v-2a4 4 0 00-5-3.8M9 20H4v-2a4 4 0 015-3.8M15 11a3 3 0 11-6 0 3 3 0 016 0z',
    },
    {
        'label': 'AI, ML & Data',
        'query': 'AI',
        'color': 'blue',
        'icon_path': 'M3 21h18M5 21V9l7-4 7 4v12M9 21v-6h6v6',
    },
    {
        'label': 'Content & Copywriting',
        'query': 'Content',
        'color': 'pink',
        'icon_path': 'M9 14h6M9 18h6M7 3h7l5 5v13H7z',
    },
    {
        'label': 'Video & Animation',
        'query': 'Video',
        'color': 'violet',
        'icon_path': 'M9 18h6m-5 3h4m-6-9a6 6 0 1112 0c0 2.2-1.2 3.4-2.5 4.5-.8.7-1.5 1.4-1.5 2.5H8c0-1.1-.7-1.8-1.5-2.5C5.2 15.4 4 14.2 4 12z',
    },
    {
        'label': 'Business & Growth Consulting',
        'query': 'Consulting',
        'color': 'teal',
        'icon_path': 'M12 21s-7-4.5-7-10a4 4 0 017-2.6A4 4 0 0119 11c0 5.5-7 10-7 10z',
    },
]


def _agencies_context(request):
    get_data = request.GET if hasattr(request, 'GET') else {}
    query = get_data.get('q', '').strip() if hasattr(request, 'GET') else (request if isinstance(request, str) else '')

    # Compute cache key for the template fragment (hero + sidebar + card grid).
    # Set to None if the caller (agencies_request_view) passes a string.
    agency_cache_key = _compute_agency_cache_key(get_data) if hasattr(request, 'GET') else None
    
    location = get_data.get('location', '')
    skill_category = get_data.get('skill_category', '')
    size = get_data.get('size', '')
    rating_filter = get_data.get('rating', '')
    verified_only = get_data.get('verified_only', 'true' if not get_data else '')
    sort_by = get_data.get('sort', 'Most Recommended')

    agencies = Agency.objects.all()
    if verified_only == 'true':
        agencies = agencies.filter(is_verified=True)

    if query:
        agencies = agencies.filter(
            Q(name__icontains=query) |
            Q(city__icontains=query) |
            Q(description__icontains=query) |
            Q(skill_categories__icontains=query)
        )

    if location and location != 'All Locations':
        agencies = agencies.filter(Q(city__icontains=location) | Q(location__icontains=location))

    if skill_category and skill_category != 'All Skill Categories':
        agencies = agencies.filter(skill_categories__icontains=skill_category)

    if size in ('Boutique (1-5 Creators)', 'Boutique (1-5 Creators)', 'boutique'):
        agencies = [f for f in agencies if f.actual_creator_count <= 5]
    elif size in ('Medium (6-15 Creators)', 'Medium (6-15 Creators)', 'medium'):
        agencies = [f for f in agencies if 6 <= f.actual_creator_count <= 15]
    elif size in ('Large (16+ Creators)', 'Large (16+ Creators)', 'large'):
        agencies = [f for f in agencies if f.actual_creator_count >= 16]

    agencies_list = list(agencies)
    if rating_filter and rating_filter != 'All':
        try:
            min_rating = float(rating_filter.replace('+', '').replace('☆', '').strip())
            agencies_list = [f for f in agencies_list if f.rating >= min_rating]
        except ValueError:
            pass

    if 'Highest Rated' in sort_by or sort_by == 'rated':
        agencies_list.sort(key=lambda f: f.rating, reverse=True)
    elif 'Most Creators' in sort_by or 'Most Creators' in sort_by or sort_by in ('creators', 'creators'):
        agencies_list.sort(key=lambda f: f.actual_creator_count, reverse=True)
    elif 'Alphabetical' in sort_by or sort_by == 'alpha':
        agencies_list.sort(key=lambda f: f.name.lower())
    else:  # Most Recommended
        agencies_list.sort(key=lambda f: (f.rating, f.actual_creator_count), reverse=True)

    verified_agencies = Agency.objects.filter(is_verified=True)
    skill_categories = []
    for area in AGENCY_SKILL_CATEGORIES:
        skill_categories.append({
            **area,
            'count': verified_agencies.filter(skill_categories__icontains=area['query']).count(),
        })

    return {
        'agencies': agencies_list,
        'featured_agencies': agencies_list[:4],
        'query': query,
        'selected_location': location,
        'selected_skill_category': skill_category,
        'selected_size': size,
        'selected_rating': rating_filter or 'All',
        'verified_only': verified_only,
        'sort_by': sort_by,
        'skill_categories': skill_categories,
        'verified_agency_count': verified_agencies.count(),
        'agency_cache_key': agency_cache_key,
    }


def agencies_list_view(request):
    """
    Public discovery page for verified Agencies.
    """
    return render(request, 'profiles/agencies/list.html', _agencies_context(request))


def agencies_directory_view(request):
    """
    Full directory of verified Agencies.
    """
    return render(request, 'profiles/agencies/list.html', _agencies_context(request))


def agency_detail_view(request, pk):
    """
    Detailed profile for a Agency.
    Shows description, office images, and team members.
    """
    agency = get_object_or_404(Agency, pk=pk)

    # Fetch team members (verified creators)
    team = agency.creators.filter(is_verified=True).select_related('user')
    if not team.exists():
        team = agency.creators.all().select_related('user')

    # Fetch office images
    office_images = agency.images.all()

    # Split skill categories into a list for the template
    skill_categories_list = [area.strip() for area in agency.skill_categories.split(',') if area.strip()] if agency.skill_categories else agency.skill_category_list

    return render(request, 'profiles/agencies/detail.html', {
        'agency': agency,
        'team': team,
        'office_images': office_images,
        'skill_categories_list': skill_categories_list,
    })


def agency_request_view(request):
    """
    Form for Agencies to request to be added.
    """
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        website = request.POST.get('website', '').strip()
        city = request.POST.get('city', '').strip()
        description = request.POST.get('description', '').strip()

        logo = request.FILES.get('logo')

        if name and email:
            if Agency.objects.filter(name=name).exists():
                 messages.error(request, "A agency with this name already exists.")
            else:
                Agency.objects.create(
                    name=name,
                    email=email,
                    phone=phone,
                    website=website if website else None,
                    city=city,
                    description=description,
                    logo=logo,
                    is_verified=False # Pending approval
                )
                messages.success(request, "Your request has been submitted successfully. We will review it shortly.")
                return redirect('agencies_list')
        else:
             messages.error(request, "Please fill in all required fields.")

    return render(request, 'profiles/agencies/request.html')


# ═══════════════════════════════════════════════════════════════════════════════
# Agency Aliases (AfroCraft Domain Convergence)
# ═══════════════════════════════════════════════════════════════════════════════
