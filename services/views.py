from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render

from profiles.models import County, CreatorProfile

from .models import (
    SERVICE_PROVIDER_ROLES,
    CreatorService,
    DeliveryUnit,
    Service,
    ServiceCategory,
    ServiceOnboardingRequest,
    ServiceProviderAccess,
)


def get_all_services_with_counts():
    return Service.objects.filter(is_active=True).select_related("category").annotate(
        creator_count=Count(
            "creator_offerings",
            filter=Q(
                creator_offerings__is_active=True,
                creator_offerings__creator__is_verified=True,
                creator_offerings__creator__user__role__in=SERVICE_PROVIDER_ROLES,
            ),
            distinct=True,
        )
    ).order_by("sort_order", "id")


def get_service_categories_with_counts():
    return ServiceCategory.objects.filter(is_active=True).annotate(
        service_count=Count("services", filter=Q(services__is_active=True), distinct=True),
    ).order_by("sort_order", "name")


def get_sidebar_counts():
    """
    Computes dynamic service counts per skill category for the services sidebar.
    """
    practice_counts = dict(
        Service.objects.filter(is_active=True).values_list("skill_category").annotate(count=Count("id"))
    )

    counts = {"all": Service.objects.filter(is_active=True).count()}
    counts.update({value: practice_counts.get(value, 0) for value in CreatorProfile.Skill.values})
    return counts


def parse_positive_int(value):
    if not value:
        return None
    try:
        parsed = int(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    return parsed if parsed >= 0 else None


def parse_tag_list(value):
    if not value:
        return []
    return [tag.strip() for tag in value.split(",") if tag.strip()][:6]


def services_index_view(request):
    """
    Main digital services and skill categories directory page.
    """
    services = get_all_services_with_counts()
    counts = get_sidebar_counts()

    category_counts = dict(
        CreatorProfile.objects.values_list("skill_category").annotate(count=Count("id"))
    )

    categories = [
        {
            "name": "Web & App Development",
            "skill_category": "WEB_DEV",
            "slug": "web-app-development",
            "description": "Full-stack websites, mobile applications, robust backend APIs, and custom software systems.",
            "icon": "M3 4h18v12H3zM8 20h8m-4-4v4",
            "skills": ["Python & Django", "React & Next.js", "Flutter & React Native", "REST & GraphQL APIs"],
            "badge": "High Demand",
            "creator_count": category_counts.get("WEB_DEV", 0),
        },
        {
            "name": "UI/UX & Product Design",
            "skill_category": "UI_UX",
            "slug": "ui-ux-design",
            "description": "User experience research, wireframing, design systems, and clickable Figma prototypes.",
            "icon": "m12 3 2.2 5.8L20 11l-5.8 2.2L12 19l-2.2-5.8L4 11l5.8-2.2L12 3Z",
            "skills": ["Figma & FigJam", "Design Systems", "Mobile UI", "Interactive Prototyping"],
            "badge": "Popular",
            "creator_count": category_counts.get("UI_UX", 0),
        },
        {
            "name": "Graphic & Brand Identity",
            "skill_category": "GRAPHIC_DESIGN",
            "slug": "graphic-brand-design",
            "description": "Distinctive logos, typography, complete brand books, packaging, and marketing collateral.",
            "icon": "M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z",
            "skills": ["Logo Design", "Brand Guidelines", "Vector Art", "Social Media Kits"],
            "badge": "Creative",
            "creator_count": category_counts.get("GRAPHIC_DESIGN", 0),
        },
        {
            "name": "AI, ML & Automation",
            "skill_category": "AI_DATA",
            "slug": "ai-data-science",
            "description": "Machine learning models, generative AI integrations, workflow automation, and analytics dashboards.",
            "icon": "M12 3v18m9-9H3m15.4-6.4-12.8 12.8m0-12.8 12.8 12.8",
            "skills": ["OpenAI & LLMs", "Python Automation", "Data Dashboards", "AI Agents & Bots"],
            "badge": "Trending",
            "creator_count": category_counts.get("AI_DATA", 0),
        },
        {
            "name": "Content & Copywriting",
            "skill_category": "CONTENT_WRITING",
            "slug": "content-copywriting",
            "description": "High-converting SEO website copy, technical articles, executive ghostwriting, and multilingual localization.",
            "icon": "M4 5h16M4 10h10M4 15h16M4 20h10",
            "skills": ["SEO Articles", "Technical Docs", "Sales Copy", "English & Swahili"],
            "badge": "Essential",
            "creator_count": category_counts.get("CONTENT_WRITING", 0),
        },
        {
            "name": "Digital Marketing & Growth",
            "skill_category": "DIGITAL_MARKETING",
            "slug": "digital-marketing",
            "description": "Targeted social media management, Google Ads, SEO technical audits, and performance marketing campaigns.",
            "icon": "M3 11v2h4l9 5V6l-9 5H3Zm4 2 2 7h4l-2-6m9-3 2-2m-2 7 2 2",
            "skills": ["SEO Audits", "Paid Ad Campaigns", "Social Media Growth", "Email Marketing"],
            "badge": "Growth",
            "creator_count": category_counts.get("DIGITAL_MARKETING", 0),
        },
        {
            "name": "Video Editing & Animation",
            "skill_category": "VIDEO_ANIMATION",
            "slug": "video-animation",
            "description": "Professional video editing, dynamic motion graphics, 2D/3D explainer videos, and social reels.",
            "icon": "m4 6 8 6-8 6V6Zm9 4 7-4v12l-7-4",
            "skills": ["Premiere Pro", "After Effects", "Reels & Shorts", "Explainer Videos"],
            "badge": "Visuals",
            "creator_count": category_counts.get("VIDEO_ANIMATION", 0),
        },
        {
            "name": "Audio & Voice Production",
            "skill_category": "AUDIO_MUSIC",
            "slug": "audio-music",
            "description": "Voiceover artists (English & Swahili), podcast editing, audio mixing, mastering, and sound design.",
            "icon": "M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z",
            "skills": ["Voiceover", "Podcast Mastering", "Audio Cleanup", "Sound Design"],
            "badge": "Studio",
            "creator_count": category_counts.get("AUDIO_MUSIC", 0),
        },
    ]

    context = {
        "services": services,
        "counts": counts,
        "service_categories": get_service_categories_with_counts(),
        "skill_categories": CreatorProfile.Skill.choices,
        "marketplace_categories": categories,
        "counties": County.choices,
    }
    return render(request, "services/index.html", context)


def service_detail_view(request, slug):
    """
    Exclusive service landing page displaying verified professionals offering this service.
    """
    service = get_object_or_404(Service, slug=slug, is_active=True)
    all_services = get_all_services_with_counts()

    # Base query: only show active offerings from verified creators.
    creator_services = CreatorService.objects.select_related("creator", "creator__user").filter(
        service=service,
        creator__is_verified=True,
        is_active=True,
        creator__user__role__in=SERVICE_PROVIDER_ROLES,
    )

    # Apply search and filters
    search_query = request.GET.get("search", "")
    city_query = request.GET.get("city", "")
    experience_query = request.GET.get("experience", "")
    sort_query = request.GET.get("sort", "recommended")

    if search_query:
        creator_services = creator_services.filter(
            Q(creator__user__first_name__icontains=search_query) |
            Q(creator__user__last_name__icontains=search_query) |
            Q(creator__bio__icontains=search_query) |
            Q(custom_description__icontains=search_query)
        )

    if city_query:
        creator_services = creator_services.filter(creator__city=city_query)

    if experience_query:
        try:
            years = int(experience_query)
            if years == 1:
                # 1-3 years
                creator_services = creator_services.filter(creator__years_of_experience__range=(1, 3))
            elif years == 3:
                # 3-5 years
                creator_services = creator_services.filter(creator__years_of_experience__range=(3, 5))
            elif years == 5:
                # 5-8 years
                creator_services = creator_services.filter(creator__years_of_experience__range=(5, 8))
            elif years == 8:
                # 8+ years
                creator_services = creator_services.filter(creator__years_of_experience__gte=8)
        except ValueError:
            pass

    if sort_query == "price_low":
        creator_services = creator_services.order_by("-creator__is_promoted", "-creator__is_sponsored", "-is_featured", "price", "-creator__likes_count", "-creator__rating")
    elif sort_query == "fastest":
        creator_services = creator_services.order_by("-creator__is_promoted", "-creator__is_sponsored", "-is_featured", "delivery_time_max", "delivery_time_min", "-creator__likes_count", "-creator__rating")
    elif sort_query == "rating":
        creator_services = creator_services.order_by("-creator__is_promoted", "-creator__is_sponsored", "-is_featured", "-creator__rating", "-creator__likes_count", "-creator__years_of_experience")
    elif sort_query == "experience":
        creator_services = creator_services.order_by("-creator__is_promoted", "-creator__is_sponsored", "-is_featured", "-creator__years_of_experience", "-creator__likes_count", "-creator__rating")
    else:
        creator_services = creator_services.order_by("-creator__is_promoted", "-creator__is_sponsored", "-is_featured", "-creator__likes_count", "sort_order", "-creator__rating", "-creator__years_of_experience")

    creator_cards = []
    result_count = creator_services.count()

    for offering in creator_services[:18]:
        r = float(offering.creator.rating or 0)
        star_list = []
        for s in range(1, 6):
            if r >= s - 0.25:
                star_list.append("full")
            elif r >= s - 0.75:
                star_list.append("half")
            else:
                star_list.append("empty")

        is_liked = False
        if request.user.is_authenticated:
            is_liked = offering.creator.liked_by.filter(pk=request.user.pk).exists()

        creator_cards.append({
            "profile": offering.creator,
            "description": offering.custom_description or offering.creator.bio,
            "price_note": f"KSh {offering.price:,.0f}",
            "price_caption": "per service",
            "service_label": service.name,
            "role_label": offering.creator.user.get_role_display(),
            "delivery_time": offering.delivery_time_label,
            "service_tags": offering.service_tags[:4] if offering.service_tags else [],
            "is_featured": offering.is_featured,
            "is_promoted": offering.creator.is_promoted or offering.creator.is_sponsored or offering.is_featured,
            "likes_count": offering.creator.likes_count,
            "is_liked": is_liked,
            "rating": round(r, 1),
            "review_count": offering.creator.review_count,
            "stars": star_list,
            "is_fallback": False,
        })

    context = {
        "service": service,
        "all_services": all_services,
        "creator_services": creator_services,
        "creator_cards": creator_cards,
        "result_count": result_count,
        "counts": get_sidebar_counts(),
        "counties": County.choices,
        "search_query": search_query,
        "city_query": city_query,
        "experience_query": experience_query,
        "sort_query": sort_query,
    }
    return render(request, "services/detail.html", context)


@login_required
def manage_services_view(request):
    """
    Read-only service assignment page for creators.

    Service onboarding is admin-owned. Staff users are sent directly to the
    Django admin assignment screen; creators can only view their assignments.
    """
    user = request.user
    if user.is_staff:
        return redirect("admin:services_creatorservice_changelist")

    if not user.is_creator:
        return redirect("dashboard")

    try:
        creator_profile = user.creator_profile
    except CreatorProfile.DoesNotExist:
        messages.error(request, "Please set up your creator profile first.")
        return redirect("dashboard")

    service_access, _ = ServiceProviderAccess.objects.get_or_create(creator=creator_profile)

    if request.method == "POST":
        service_id = request.POST.get("service_id")
        requested_service_name = request.POST.get("requested_service_name", "").strip()
        requested_price = request.POST.get("requested_price", "").strip()
        requested_delivery_time_min = parse_positive_int(request.POST.get("requested_delivery_time_min"))
        requested_delivery_time_max = parse_positive_int(request.POST.get("requested_delivery_time_max"))
        requested_delivery_time_unit = request.POST.get("requested_delivery_time_unit") or DeliveryUnit.BUSINESS_DAYS
        requested_tags = parse_tag_list(request.POST.get("requested_tags", ""))
        message = request.POST.get("message", "").strip()

        if not service_id:
            messages.error(request, "Choose a service before sending an onboarding request.")
            return redirect("manage_services")

        service = None
        service_label = requested_service_name
        if service_id == "__other__":
            if not requested_service_name:
                messages.error(request, "Tell us the service you want to offer.")
                return redirect("manage_services")
        else:
            service = get_object_or_404(Service, pk=service_id)
            service_label = service.name

        price = None
        if requested_price:
            try:
                price = Decimal(requested_price.replace(",", ""))
                if price < 0:
                    raise ValueError()
            except (InvalidOperation, ValueError):
                messages.error(request, "Please enter a valid requested price.")
                return redirect("manage_services")

        if (
            requested_delivery_time_min is not None
            and requested_delivery_time_max is not None
            and requested_delivery_time_min > requested_delivery_time_max
        ):
            messages.error(request, "Maximum delivery time cannot be less than the minimum.")
            return redirect("manage_services")

        if requested_delivery_time_unit not in DeliveryUnit.values:
            requested_delivery_time_unit = DeliveryUnit.BUSINESS_DAYS

        duplicate_request = ServiceOnboardingRequest.objects.filter(
            creator=creator_profile,
            status__in=[
                ServiceOnboardingRequest.Status.PENDING,
                ServiceOnboardingRequest.Status.NEEDS_PAYMENT,
            ],
        )
        if service:
            duplicate_request = duplicate_request.filter(service=service)
        else:
            duplicate_request = duplicate_request.filter(
                service__isnull=True,
                requested_service_name__iexact=requested_service_name,
            )

        if duplicate_request.exists():
            messages.info(request, f"You already have a pending request for {service_label}.")
            return redirect("manage_services")

        try:
            ServiceOnboardingRequest.objects.create(
                creator=creator_profile,
                service=service,
                requested_service_name=requested_service_name if not service else "",
                requested_price=price,
                requested_delivery_time_min=requested_delivery_time_min,
                requested_delivery_time_max=requested_delivery_time_max,
                requested_delivery_time_unit=requested_delivery_time_unit,
                requested_tags=requested_tags,
                message=message,
                status=(
                    ServiceOnboardingRequest.Status.PENDING
                    if service_access.can_use_unlimited_services or service_access.active_assignment_count < service_access.service_limit
                    else ServiceOnboardingRequest.Status.NEEDS_PAYMENT
                ),
            )
            if service_access.can_use_unlimited_services or service_access.active_assignment_count < service_access.service_limit:
                messages.success(request, f"Your request to offer {service_label} has been sent to the admin team.")
            else:
                messages.info(
                    request,
                    f"Your request for {service_label} was saved, but you have used all {service_access.service_limit} active service slots. Admin can unlock more after payment.",
                )
        except IntegrityError:
            messages.info(request, f"You already have a pending request for {service_label}.")
        return redirect("manage_services")

    assigned_services = CreatorService.objects.select_related("service").filter(
        creator=creator_profile,
    ).order_by("service__name")
    assigned_service_ids = assigned_services.values_list("service_id", flat=True)
    pending_requests = ServiceOnboardingRequest.objects.select_related("service").filter(
        creator=creator_profile,
        status__in=[
            ServiceOnboardingRequest.Status.PENDING,
            ServiceOnboardingRequest.Status.NEEDS_PAYMENT,
        ],
    )
    pending_service_ids = pending_requests.filter(service__isnull=False).values_list("service_id", flat=True)
    available_services = Service.objects.exclude(
        id__in=assigned_service_ids,
    ).exclude(
        id__in=pending_service_ids,
    )

    context = {
        "assigned_services": assigned_services,
        "pending_requests": pending_requests,
        "available_services": available_services,
        "service_access": service_access,
        "delivery_units": DeliveryUnit.choices,
    }
    return render(request, "services/manage.html", context)
