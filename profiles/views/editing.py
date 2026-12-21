import logging
import uuid
from contextlib import suppress

from allauth.mfa.utils import is_mfa_enabled
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django_ratelimit.decorators import ratelimit

from accounts.email_verification import send_verification_email
from common.file_validators import image_file_from_data_url, validate_image_file
from community.notifications import create_notification
from profiles.models import Agency, CreatorProfile, SavedCreator
from users.models import User

logger = logging.getLogger(__name__)


@login_required
def edit_profile_view(request):
    """Edit creator profile."""
    user = request.user

    if user.role == User.Role.CLIENT:
        return redirect('client_edit_profile')

    if not user.is_creator:
        return redirect('dashboard')

    try:
        profile = user.creator_profile
    except CreatorProfile.DoesNotExist:
        return redirect('creator_profile_setup')

    if request.method == 'POST':
        if user.profile_update_count >= 3:
            messages.error(request, 'You have reached the maximum number of profile updates allowed (3).')
            return redirect('dashboard')

        profile.city = request.POST.get('city', profile.city)
        profile.skill_category = request.POST.get('skill_category', profile.skill_category)
        profile.bio = request.POST.get('bio', profile.bio)
        profile.phone = request.POST.get('phone', profile.phone)

        try:
            years = int(request.POST.get('years_of_experience', 0) or 0)
            if years < 0:
                messages.error(request, 'Years of experience cannot be negative.')
                return redirect('edit_profile')
            profile.years_of_experience = years

            projects_completed = int(request.POST.get('projects_completed', profile.projects_completed) or 0)
            if projects_completed < 0:
                messages.error(request, 'Projects completed cannot be negative.')
                return redirect('edit_profile')
            profile.projects_completed = projects_completed

            hourly_rate = int(request.POST.get('hourly_rate', 0) or 0)
            if hourly_rate < 0:
                messages.error(request, 'Hourly rate cannot be negative.')
                return redirect('edit_profile')
            profile.hourly_rate = hourly_rate
        except (ValueError, TypeError):
            messages.error(request, 'Please enter valid numbers for experience, projects, and rate.')
            return redirect('edit_profile')

        profile.education = request.POST.get('education', profile.education)
        profile.languages = request.POST.get('languages', profile.languages)

        agency_id = request.POST.get('agency')
        if agency_id:
            with suppress(Agency.DoesNotExist):
                profile.agency = Agency.objects.get(pk=agency_id, is_verified=True)
        else:
             profile.agency = None

        cropped_image_data = request.POST.get('cropped_image_data', '')
        if cropped_image_data and cropped_image_data.startswith('data:image'):
            try:
                image_mime = cropped_image_data.split(';', 1)[0][5:]
                image_ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/gif": ".gif", "image/webp": ".webp"}.get(image_mime)
                if not image_ext:
                    raise ValidationError("Choose a valid JPEG, PNG, GIF, or WebP image.")
                filename = f"creator_{user.pk}_{uuid.uuid4().hex}{image_ext}"
                image = image_file_from_data_url(cropped_image_data, name=filename)
                if image.size > 2 * 1024 * 1024:
                    raise ValidationError("Profile image must be less than 2MB.")
                profile.profile_image.save(filename, image, save=False)
            except ValidationError as exc:
                messages.error(request, ' '.join(exc.messages))
                return redirect('edit_profile')
        elif request.FILES.get('profile_image'):
            image = request.FILES['profile_image']
            if image.size > 2 * 1024 * 1024:
                messages.error(request, 'Profile image must be less than 2MB.')
                return redirect('edit_profile')
            try:
                validate_image_file(image)
            except ValidationError as exc:
                messages.error(request, ' '.join(exc.messages))
                return redirect('edit_profile')
            profile.profile_image = image

        profile.save()

        user.first_name = request.POST.get('first_name', user.first_name)
        user.last_name = request.POST.get('last_name', user.last_name)

        user.profile_update_count += 1
        user.save()

        updates_left = 3 - user.profile_update_count
        messages.success(request, f'Profile updated successfully! ({updates_left} updates permitted remaining)')
        return redirect('dashboard')

    agencies = Agency.objects.filter(is_verified=True).order_by('name')
    return render(request, 'dashboard/edit_profile.html', {'profile': profile, 'agencies': agencies})


@login_required
def client_edit_profile_view(request):
    """Edit client profile (basic info only)."""
    user = request.user

    if user.role != User.Role.CLIENT:
        return redirect('edit_profile')

    if request.method == 'POST':
        if user.profile_update_count >= 3:
            messages.error(request, 'You have reached the maximum number of profile updates allowed (3).')
            return redirect('dashboard')

        user.first_name = request.POST.get('first_name', user.first_name).strip()
        user.last_name = request.POST.get('last_name', user.last_name).strip()

        cropped_image_data = request.POST.get('cropped_image_data', '')
        if cropped_image_data and cropped_image_data.startswith('data:image'):
            image_mime = cropped_image_data.split(';', 1)[0][5:]
            image_ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/gif": ".gif", "image/webp": ".webp"}.get(image_mime)
            if not image_ext:
                messages.error(request, 'Choose a valid JPEG, PNG, GIF, or WebP image.')
                return redirect('client_edit_profile')
            filename = f"profile_{user.pk}_{uuid.uuid4().hex}{image_ext}"
            try:
                image = image_file_from_data_url(cropped_image_data, name=filename)
            except ValidationError as exc:
                messages.error(request, ' '.join(exc.messages))
                return redirect('client_edit_profile')
            user.profile_image.save(filename, image, save=False)
        elif request.FILES.get('profile_image'):
            image = request.FILES['profile_image']
            try:
                validate_image_file(image)
            except ValidationError as exc:
                messages.error(request, ' '.join(exc.messages))
                return redirect('client_edit_profile')
            user.profile_image = image

        user.profile_update_count += 1
        user.save()

        updates_left = 3 - user.profile_update_count
        messages.success(request, f'Profile updated successfully! ({updates_left} updates permitted remaining)')
        return redirect('dashboard')

    return render(request, 'dashboard/client_edit_profile.html')


@login_required
@ratelimit(key="user", rate="10/h", method="POST", block=True)
def account_settings_view(request):
    """Account settings - change password, email."""
    user = request.user

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'change_password':
            current_password = request.POST.get('current_password', '')
            new_password = request.POST.get('new_password', '')
            confirm_password = request.POST.get('confirm_password', '')

            if not user.check_password(current_password):
                messages.error(request, 'Current password is incorrect.')
            elif new_password != confirm_password:
                messages.error(request, 'New passwords do not match.')
            else:
                try:
                    validate_password(new_password, user=user)
                except ValidationError as exc:
                    messages.error(request, ' '.join(exc.messages))
                else:
                    user.set_password(new_password)
                    user.save(update_fields=['password'])
                    from django.contrib.auth import update_session_auth_hash

                    update_session_auth_hash(request, user)
                    messages.success(request, 'Password changed successfully!')
                    return redirect('account_settings')

        elif action == 'update_email':
            new_email = request.POST.get('new_email', '').strip().lower()
            current_password = request.POST.get('current_password', '')
            if not user.check_password(current_password):
                messages.error(request, 'Confirm your current password before changing your email.')
            elif not new_email or new_email == user.email:
                messages.info(request, 'Enter a different email address to change it.')
            else:
                try:
                    validate_email(new_email)
                except ValidationError:
                    messages.error(request, 'Enter a valid email address.')
                else:
                    if User.objects.filter(email__iexact=new_email).exclude(pk=user.pk).exists():
                        messages.error(request, 'This email is already in use.')
                    elif send_verification_email(
                        user,
                        request,
                        recipient_email=new_email,
                        purpose='email_change',
                    ):
                        messages.success(request, 'Check the new inbox to confirm the email change.')
                        return redirect('account_settings')
                    else:
                        messages.error(request, 'The confirmation email could not be sent. Please try again later.')

    return render(request, 'dashboard/settings.html', {"is_mfa_enabled": is_mfa_enabled(user)})


@login_required
def saved_creators_view(request):
    """View client's saved/bookmarked creators."""
    user = request.user

    if user.role != User.Role.CLIENT:
        return redirect('dashboard')

    saved = SavedCreator.objects.filter(client=user).select_related('creator__user').order_by('-saved_at')

    return render(request, 'dashboard/saved_creators.html', {'saved_creators': saved})


def toggle_save_creator_view(request, pk):
    """Toggle save/like a creator (AJAX endpoint)."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Login required to like profiles', 'login_required': True}, status=401)

    creator = get_object_or_404(CreatorProfile, pk=pk)

    saved_creator, created = SavedCreator.objects.get_or_create(
        client=request.user,
        creator=creator
    )

    if not created:
        saved_creator.delete()
        creator.liked_by.remove(request.user)
        creator.likes_count = SavedCreator.objects.filter(creator=creator).count()
        creator.save(update_fields=['likes_count', 'updated_at'])
        return JsonResponse({'saved': False, 'liked': False, 'likes_count': creator.likes_count, 'message': 'Creator unliked'})

    creator.liked_by.add(request.user)
    creator.likes_count = SavedCreator.objects.filter(creator=creator).count()
    creator.save(update_fields=['likes_count', 'updated_at'])

    if creator.user_id != request.user.id:
        create_notification(
            recipient=creator.user,
            title="Profile Liked",
            message=f"{request.user.get_full_name() or request.user.username} liked your creator profile",
            link=f"/profile/{request.user.username}/",
        )

    return JsonResponse({'saved': True, 'liked': True, 'likes_count': creator.likes_count, 'message': 'Creator liked successfully'})
