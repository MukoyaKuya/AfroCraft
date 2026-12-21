from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.pagination import LimitOffsetPagination, paginate

from api.schemas import CreatorDetailOutput, CreatorListOutput
from profiles.models import CreatorProfile

router = Router()


@router.get("/", response=list[CreatorListOutput])
@paginate(LimitOffsetPagination)
def list_creators(request, skill_category: str | None = None, city: str | None = None):
    """List creators with optional filtering by skill category and city."""
    queryset = CreatorProfile.objects.select_related("user").filter(is_verified=True).order_by("-created_at", "-id")
    if skill_category:
        queryset = queryset.filter(skill_category=skill_category)
    if city:
        queryset = queryset.filter(city=city)
    return queryset


@router.get("/{int:creator_id}/", response=CreatorDetailOutput)
def get_creator(request, creator_id: int):
    """Retrieve detailed profile of a specific creator."""
    profile = get_object_or_404(CreatorProfile.objects.select_related("user"), id=creator_id)
    return {
        "id": profile.id,
        "name": profile.user.get_full_name() or profile.user.username,
        "username": profile.user.username,
        "skill_category": profile.get_skill_category_display(),
        "city": profile.get_city_display(),
        "rating": profile.rating,
        "review_count": profile.review_count,
        "years_of_experience": profile.years_of_experience,
        "hourly_rate": profile.hourly_rate,
        "avatar_url": profile.avatar_url,
        "is_verified": profile.is_verified,
        "bio": profile.bio,
        "website_url": profile.website_url,
        "linkedin_url": profile.linkedin_url,
        "languages": profile.languages,
        "education": profile.education,
        "is_currently_sponsored": profile.is_currently_sponsored,
    }
