import logging

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from bookings.models import Appointment
from community.notifications import create_notification
from payments.models import Wallet
from profiles.models import County, CreatorProfile
from profiles.views.utils import _get_request_id, agency_admin_required
from security.audit_service import AuditService
from users.models import User
from workrooms.models import WorkNote, WorkRoom

logger = logging.getLogger(__name__)


@agency_admin_required
def agency_dashboard_view(request):
    """
    Agency dashboard displaying associates, workrooms, appointments, and billing overview.
    """
    agency = request.agency
    logger.info(
        "Agency dashboard view agency=%s user=%s request_id=%s",
        agency.name, request.user.username, _get_request_id(request),
    )
    associates = CreatorProfile.objects.filter(agency=agency).select_related('user')
    associate_users = [assoc.user for assoc in associates]

    workrooms = WorkRoom.objects.filter(
        creator__in=associate_users
    ).select_related('client', 'creator', 'job').order_by('-updated_at')

    appointments = Appointment.objects.filter(
        creator__agency=agency
    ).select_related('client', 'creator__user').order_by('-date', '-time')

    wallets = Wallet.objects.filter(user__in=associate_users)
    total_earnings = sum(w.balance for w in wallets)

    return render(request, 'agency_portal/dashboard.html', {
        'agency': agency,
        'associates': associates,
        'workrooms': workrooms,
        'appointments': appointments,
        'total_earnings': total_earnings,
        'counties': County.choices
    })


@agency_admin_required
@require_POST
def agency_assign_project_view(request):
    """
    POST endpoint to delegate/reassign a WorkRoom to a different associate within the same agency.
    """
    room_id = request.POST.get('room_id')
    new_creator_id = request.POST.get('creator_id')

    if not room_id or not new_creator_id:
        return JsonResponse({'error': 'Missing room_id or creator_id'}, status=400)

    room = get_object_or_404(WorkRoom, pk=room_id)
    new_creator = get_object_or_404(User, pk=new_creator_id, role=User.Role.CREATOR)

    agency = request.agency
    try:
        CreatorProfile.objects.get(user=room.creator, agency=agency)
        new_profile = CreatorProfile.objects.get(user=new_creator, agency=agency)
    except CreatorProfile.DoesNotExist:
        return JsonResponse({'error': 'Unauthorized reassignment. Creators must belong to your agency.'}, status=403)

    if room.status == WorkRoom.Status.CLOSED:
        return JsonResponse({'error': 'Cannot reassign a closed workroom.'}, status=400)

    old_creator = room.creator
    room.creator = new_creator
    room.save(update_fields=['creator', 'updated_at'])

    if room.appointment:
        room.appointment.creator = new_profile
        room.appointment.save(update_fields=['creator'])

    AuditService.log_resource_event(
        request=request,
        event_type='role_change',
        resource_type='WorkRoom',
        resource_id=room.id,
        details={
            'old_creator_id': old_creator.id,
            'new_creator_id': new_creator.id,
            'agency_id': agency.id
        },
        severity='medium'
    )

    admin_name = request.user.get_full_name() or request.user.username
    old_name = old_creator.get_full_name() or old_creator.username
    new_name = new_creator.get_full_name() or new_creator.username
    system_msg = f"🔄 Case reassigned by Agency Admin ({admin_name}) from {old_name} to {new_name}."

    WorkNote.objects.create(
        room=room,
        author=request.user,
        content=system_msg
    )

    create_notification(
        recipient=room.client,
        title="Creator Reassigned",
        message=f"Your case '{room.title}' has been reassigned to {new_name}.",
        link=reverse('workroom_detail', args=[room.id])
    )
    create_notification(
        recipient=new_creator,
        title="New Case Assigned",
        message=f"You have been assigned to case '{room.title}' by the Agency Admin.",
        link=reverse('workroom_detail', args=[room.id])
    )
    create_notification(
        recipient=old_creator,
        title="Case Reassigned",
        message=f"Case '{room.title}' has been reassigned to {new_name}.",
        link=reverse('workroom_list')
    )

    messages.success(request, f"Case successfully delegated to {new_name}.")
    return redirect('agency_dashboard')


@agency_admin_required
@require_POST
def agency_manage_profile_view(request):
    """
    POST endpoint to update Agency branding and details.
    """
    agency = request.agency
    agency.description = request.POST.get('description', '').strip()
    agency.website = request.POST.get('website', '').strip()
    agency.location = request.POST.get('location', '').strip()
    agency.city = request.POST.get('city', '').strip()
    agency.phone = request.POST.get('phone', '').strip()
    agency.email = request.POST.get('email', '').strip()
    agency.full_address = request.POST.get('full_address', '').strip()
    agency.linkedin_url = request.POST.get('linkedin_url', '').strip()
    agency.twitter_url = request.POST.get('twitter_url', '').strip()

    logo = request.FILES.get('logo')
    if logo:
        if logo.size <= 5 * 1024 * 1024:
            agency.logo = logo
        else:
            messages.error(request, "Logo size must be less than 5MB.")

    banner = request.FILES.get('banner_image')
    if banner:
        if banner.size <= 5 * 1024 * 1024:
            agency.banner_image = banner
        else:
            messages.error(request, "Banner image size must be less than 5MB.")

    agency.save()

    AuditService.log_resource_event(
        request=request,
        event_type='profile_updated',
        resource_type='Agency',
        resource_id=agency.id,
        details={'updated_by': request.user.id},
        severity='medium'
    )

    messages.success(request, "Agency profile updated successfully.")
    return redirect('agency_dashboard')
