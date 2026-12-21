import json
import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from bookings.selectors import (
    recent_completed_payments_for_creator,
    recent_payouts_for_creator,
)
from bookings.services import process_mpesa_callback
from payments.models import Payment, Payout
from payments.providers.mpesa import _verify_mpesa_callback, parse_stk_callback
from profiles.models import CreatorProfile
from security.decorators import sensitive_action_required

logger = logging.getLogger(__name__)


@csrf_exempt
@require_POST
def payment_callback_view(request):
    """
    Handle M-Pesa Callback.
    """
    # Verify callback authenticity
    try:
        if not _verify_mpesa_callback(request):
            if getattr(request, "mpesa_verification_unavailable", False):
                return JsonResponse({'error': 'Payment status could not be verified; retry callback'}, status=503)
            return JsonResponse({'error': 'Payment status could not be verified'}, status=403)
    except Exception as e:
        logger.exception("Error verifying M-Pesa callback status: %s", e)
        return JsonResponse({'error': 'Callback verification error'}, status=500)

    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        logger.warning("M-Pesa appointment callback received invalid JSON")
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    try:
        data = parse_stk_callback(body)
        success, message, status_code = process_mpesa_callback(data)
        if success:
            return JsonResponse({'status': message}, status=status_code)
        return JsonResponse({'error': message}, status=status_code)
    except Exception as e:
        logger.error(f"Callback Error: {e}")
        return JsonResponse({'error': 'Internal server error'}, status=500)


@login_required
def simulate_callback_view(request):
    """
    DEV ONLY: Simulate M-Pesa Callback.
    """
    if not settings.DEBUG:
        return redirect('home')

    if request.method == 'POST':
        action = request.POST.get('action')
        payment_id = request.POST.get('payment_id')
        payment = get_object_or_404(Payment, id=payment_id)

        callback_data = {
            "Body": {
                "stkCallback": {
                    "CheckoutRequestID": payment.checkout_request_id,
                    "ResultCode": 0 if action == 'success' else 1,
                    "ResultDesc": "Success" if action == 'success' else "Failed",
                    "CallbackMetadata": {
                        "Item": [
                            {"Name": "Amount", "Value": str(payment.amount)},
                            {"Name": "MpesaReceiptNumber", "Value": "MOCK123456"}
                        ]
                    }
                }
            }
        }

        # Call the actual callback view internally
        from django.test import RequestFactory
        factory = RequestFactory()
        callback_request = factory.post(
            '/webhooks/mpesa/appointment/',
            data=json.dumps(callback_data),
            content_type='application/json'
        )
        payment_callback_view(callback_request)

        messages.success(request, f"Simulated {action} for {payment.transaction_code}")
        return redirect('simulate_callback')

    pending_payments = Payment.objects.filter(status=Payment.Status.PENDING).order_by('-created_at')

    return render(request, 'dev/simulate_callback.html', {
        'payments': pending_payments
    })


@login_required
def creator_earnings_view(request):
    """
    Creator earnings dashboard with calculations handled by model.
    """
    if not request.user.is_creator:
        return redirect('dashboard')

    try:
        profile = request.user.creator_profile
    except CreatorProfile.DoesNotExist:
        return redirect('dashboard')

    # 1. Get Stats using optimized method
    stats = profile.calculate_earnings()

    # 2. Get History
    completed_payments = recent_completed_payments_for_creator(profile)
    payouts = recent_payouts_for_creator(profile)

    commission_rate = getattr(settings, 'PLATFORM_COMMISSION_RATE', 0.07)
    commission_percent = int(commission_rate * 100)

    context = {
        'stats': stats,
        'earnings_history': completed_payments,
        'payouts': payouts,
        'commission_rate': commission_rate,
        'commission_percent': commission_percent,
    }

    return render(request, 'dashboard/earnings.html', context)


@login_required
@sensitive_action_required
def request_payout_view(request):
    """
    Handle payout request securely with atomic transaction.
    """
    if request.method != 'POST' or not request.user.is_creator:
        return redirect('creator_earnings')

    # Security Check 1: Session age verification (must have authenticated within the last 24 hours)
    if request.user.last_login:
        session_age = (timezone.now() - request.user.last_login).total_seconds()
        if session_age > 86400:  # 24 hours
            messages.error(request, "For your security, please log out and log in again before requesting a withdrawal.")
            return redirect('creator_earnings')

    try:
        with transaction.atomic():
            # Lock profile row to prevent race conditions logic
            profile = CreatorProfile.objects.select_for_update().get(user=request.user)

            # Security Check 2: Protect against unauthorized M-Pesa redirection
            # If profile was modified after the user's last login and within the last 2 hours, require re-authentication
            if (
                request.user.last_login
                and profile.updated_at > request.user.last_login
                and (timezone.now() - profile.updated_at).total_seconds() < 7200
            ):
                messages.error(request, "Your profile details were recently updated. For security, please log out and log back in before withdrawing.")
                return redirect('creator_earnings')

            stats = profile.calculate_earnings()
            balance = stats['balance']

            min_amount = getattr(settings, 'MIN_PAYOUT_AMOUNT', 50)

            if balance >= min_amount:
                # Use profile phone number as default M-Pesa number
                mpesa_number = profile.phone
                # Clean phone number
                if mpesa_number:
                    mpesa_number = mpesa_number.replace('+', '').strip()
                else:
                    messages.error(request, "Please set a phone number in your profile settings.")
                    return redirect('creator_profile_setup')

                Payout.objects.create(
                    creator=profile,
                    amount=balance,
                    mpesa_number=mpesa_number,
                    status=Payout.Status.PENDING
                )
                messages.success(request, f"Withdrawal request for KES {balance:,.2f} to {mpesa_number} submitted successfully.")
            else:
                messages.error(request, f"Insufficient funds. Minimum withdrawal is KES {min_amount}.")

    except Exception as e:
        logger.error(f"Payout Request Error: {e}")
        messages.error(request, f"Error processing request: {str(e)}")

    return redirect('creator_earnings')
