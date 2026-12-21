import logging
import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render

from common.file_validators import image_file_from_data_url, validate_image_file
from profiles.models import CreatorProfile

logger = logging.getLogger(__name__)


def _validated_profile_image(request, *, prefix):
    cropped_image_data = request.POST.get('cropped_image_data', '')
    if cropped_image_data:
        image_mime = cropped_image_data.split(';', 1)[0][5:]
        image_ext = {
            'image/jpeg': '.jpg',
            'image/png': '.png',
            'image/gif': '.gif',
            'image/webp': '.webp',
        }.get(image_mime)
        if not image_ext:
            raise ValidationError('Choose a valid JPEG, PNG, GIF, or WebP image.')
        name = f'{prefix}_{request.user.pk}_{uuid.uuid4().hex}{image_ext}'
        return image_file_from_data_url(cropped_image_data, name=name)

    image = request.FILES.get('profile_image')
    if image:
        validate_image_file(image)
    return image


def _integer_field(request, name, *, default=0):
    value = request.POST.get(name, default)
    try:
        value = int(value or 0)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f'{name.replace("_", " ").capitalize()} must be a whole number.') from exc
    if value < 0:
        raise ValidationError(f'{name.replace("_", " ").capitalize()} cannot be negative.')
    return value


@login_required
def creator_profile_setup_view(request):
    """Creator profile setup."""
    if not request.user.is_creator:
        return redirect('creators_directory')

    if hasattr(request.user, 'creator_profile'):
        return redirect('creators_directory')

    if request.method == 'POST':
        city = request.POST.get('city', '')
        skill_category = request.POST.get('skill_category', '')
        bio = request.POST.get('bio', '').strip()
        phone = request.POST.get('phone', '').strip()
        try:
            years_of_experience = _integer_field(request, 'years_of_experience')
            projects_completed = _integer_field(request, 'projects_completed')
            hourly_rate = _integer_field(request, 'hourly_rate')
            profile_image = _validated_profile_image(request, prefix='creator-profile')
        except ValidationError as exc:
            messages.error(request, ' '.join(exc.messages))
            return render(request, 'auth/creator_profile_setup.html')

        education = request.POST.get('education', '').strip()
        portfolio_url = request.POST.get('portfolio_url', '').strip()
        github_url = request.POST.get('github_url', '').strip()
        skills_list = request.POST.get('skills_list', '').strip()
        languages = request.POST.get('languages', 'English, Swahili').strip()
        website_url = request.POST.get('website_url', '').strip()
        linkedin_url = request.POST.get('linkedin_url', '').strip()

        profile = CreatorProfile(
            user=request.user,
            profile_image=profile_image,
            city=city,
            skill_category=skill_category,
            bio=bio,
            phone=phone,
            years_of_experience=years_of_experience,
            projects_completed=projects_completed,
            education=education,
            portfolio_url=portfolio_url or None,
            github_url=github_url or None,
            skills_list=skills_list,
            hourly_rate=hourly_rate,
            languages=languages,
            website_url=website_url or None,
            linkedin_url=linkedin_url or None
        )
        try:
            profile.full_clean()
        except ValidationError as exc:
            messages.error(request, ' '.join(message for messages_for_field in exc.message_dict.values() for message in messages_for_field) if hasattr(exc, 'message_dict') else ' '.join(exc.messages))
            return render(request, 'auth/creator_profile_setup.html')
        profile.save()

        return redirect('creators_directory')

    return render(request, 'auth/creator_profile_setup.html')


