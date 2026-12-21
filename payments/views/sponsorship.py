import json
import logging
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from profiles.models import CreatorProfile, Sponsorship

logger = logging.getLogger(__name__)


@login_required
def promote_profile_view(request):
    """
    Show sponsorship plans to creator.
    """
    if not request.user.is_creator:
        return redirect('dashboard')

    try:
        profile = request.user.creator_profile
    except CreatorProfile.DoesNotExist:
        return redirect('creator_profile_setup')

    active_sponsorship = None
    if profile.is_sponsored and profile.sponsorship_expiry and profile.sponsorship_expiry > timezone.now():
        active_sponsorship = {
            'tier': profile.get_sponsorship_tier_display(),
            'expiry': profile.sponsorship_expiry,
            'days_left': (profile.sponsorship_expiry - timezone.now()).days
        }

    return render(request, 'dashboard/promote_profile.html', {
        'profile': profile,
        'active_sponsorship': active_sponsorship
    })


@login_required
def initiate_sponsorship_view(request):
    """
    Initiate M-Pesa payment for sponsorship.
    """
    if request.method != 'POST' or not request.user.is_creator:
        return redirect('promote_profile')

    try:
        tier = request.POST.get('tier')
        phone_number = request.POST.get('phone_number')

        if tier not in ['WEEKLY', 'MONTHLY']:
            messages.error(request, "Invalid plan selected.")
            return redirect('promote_profile')

        profile = request.user.creator_profile

        amount = 1000 if tier == 'WEEKLY' else 3000

        phone_number = phone_number.replace('+', '').strip()
        if phone_number.startswith('0'):
            phone_number = '254' + phone_number[1:]

        from payments.providers import mpesa as mpesa_module
        mpesa = mpesa_module.MpesaService()
        callback_url = request.build_absolute_uri(reverse('sponsorship_callback'))

        if not settings.DEBUG and 'http://' in callback_url:
             callback_url = callback_url.replace('http://', 'https://')

        response = mpesa.stk_push(
            phone_number=phone_number,
            amount=amount,
            account_reference="Ujuzi.Space Boost",
            transaction_desc=f"{tier} Profile Boost",
            callback_url=callback_url
        )

        if response.get('ResponseCode') == '0':
            Sponsorship.objects.create(
                creator=profile,
                tier=tier,
                amount=amount,
                phone_number=phone_number,
                transaction_code=f"PENDING-{response.get('CheckoutRequestID')}",
                checkout_request_id=response.get('CheckoutRequestID'),
                status=Sponsorship.Status.PENDING
            )

            messages.success(request, f"Payment prompt sent to {phone_number}. Please enter your PIN to activate {tier} Boost.")
            return redirect('promote_profile')
        else:
            error_msg = response.get('ResponseDescription') or response.get('errorMessage') or "Failed to initiate payment."
            messages.error(request, error_msg)
            return redirect('promote_profile')

    except Exception as e:
        logger.error(f"Sponsorship Payment Error: {e}")
        messages.error(request, f"An error occurred: {str(e)}")
        return redirect('promote_profile')


@csrf_exempt
@require_POST
def sponsorship_callback_view(request):
    """
    Handle M-Pesa Callback for Sponsorship.

    Runtime hardening:
    - Verifies callback result with a merchant-authenticated Daraja status query
    - Uses ``transaction.atomic()`` to prevent partial updates
    - Uses ``select_for_update()`` on the Sponsorship row to prevent
      race conditions from duplicate callbacks
    - Idempotent: returns ``already_processed`` if already COMPLETED
    - Redacts transaction_code from log messages
    """
    from payments.providers.mpesa import (
        _verify_mpesa_callback,
        callback_amount_matches,
        callback_succeeded,
        parse_stk_callback,
    )

    if not _verify_mpesa_callback(request):
        logger.error("SECURITY: Rejected unverified sponsorship callback")
        if getattr(request, 'mpesa_verification_unavailable', False):
            return JsonResponse({'error': 'Payment status could not be verified; retry callback'}, status=503)
        return JsonResponse({'error': 'Payment status could not be verified'}, status=403)

    try:
        body = json.loads(request.body)
    except json.JSONDecodeError as exc:
        logger.error("Sponsorship Callback: Invalid JSON body: %s", exc)
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    data = parse_stk_callback(body)
    checkout_request_id = data.get('CheckoutRequestID')
    result_code = data.get('ResultCode')

    if not checkout_request_id:
        logger.warning("Sponsorship Callback: Missing CheckoutRequestID in payload")
        return JsonResponse({'error': 'Missing CheckoutRequestID'}, status=400)

    try:
        with transaction.atomic():
            sponsorship = (
                Sponsorship.objects
                .select_for_update()
                .filter(checkout_request_id=checkout_request_id)
                .first()
            )

            if not sponsorship:
                logger.warning(
                    "Sponsorship Callback: Unknown CheckoutRequestID: %s",
                    checkout_request_id,
                )
                return JsonResponse({'error': 'Not found'}, status=404)

            if sponsorship.status in (
                Sponsorship.Status.COMPLETED,
                Sponsorship.Status.FAILED,
            ):
                logger.info(
                    "Sponsorship Callback: Already processed (status=%s) for CRID=%s",
                    sponsorship.status,
                    checkout_request_id,
                )
                return JsonResponse({'status': 'already_processed'})

            if callback_succeeded(data):
                if not callback_amount_matches(data, sponsorship.amount):
                    logger.error("Sponsorship callback amount mismatch for CRID=%s", checkout_request_id)
                    return JsonResponse({'error': 'Payment amount mismatch; sponsorship remains pending'}, status=409)

                sponsorship.status = Sponsorship.Status.COMPLETED

                # The Daraja status query verifies the checkout result, but
                # callback receipt metadata is not independently verified.
                sponsorship.transaction_code = ""

                sponsorship.start_date = timezone.now()
                duration = 7 if sponsorship.tier == 'WEEKLY' else 30
                sponsorship.end_date = sponsorship.start_date + timedelta(days=duration)
                sponsorship.save()

                profile = sponsorship.creator
                profile.is_sponsored = True
                profile.sponsorship_tier = sponsorship.tier

                if profile.sponsorship_expiry and profile.sponsorship_expiry > timezone.now():
                    profile.sponsorship_expiry += timedelta(days=duration)
                else:
                    profile.sponsorship_expiry = sponsorship.end_date

                profile.save(update_fields=['is_sponsored', 'sponsorship_tier', 'sponsorship_expiry'])

                logger.info(
                    "Sponsorship completed: creator=%s tier=%s duration=%dd",
                    sponsorship.creator_id,
                    sponsorship.tier,
                    duration,
                )
            else:
                sponsorship.status = Sponsorship.Status.FAILED
                sponsorship.save(update_fields=['status'])

                logger.info(
                    "Sponsorship failed: creator=%s result_code=%s",
                    sponsorship.creator_id,
                    result_code,
                )

            return JsonResponse({'status': 'ok'})

    except Exception as e:
        logger.error("Sponsorship Callback Error: %s", e, exc_info=True)
        return JsonResponse({'error': 'Internal server error'}, status=500)
