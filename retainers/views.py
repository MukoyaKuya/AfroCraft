"""
Retainer Plan views — creator subscription/monthly billing.
"""
import logging
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django_ratelimit.decorators import ratelimit

from community.models import Notification
from profiles.models import CreatorProfile
from retainers.models import RetainerPlan, RetainerSubscription
from users.models import User

logger = logging.getLogger(__name__)


@login_required
def retainer_plans_view(request, creator_id):
    """
    Show all active retainer plans for a specific creator.
    Clients can subscribe from this page.
    """
    creator = get_object_or_404(CreatorProfile, pk=creator_id)
    plans = RetainerPlan.objects.filter(creator=creator, is_active=True)

    # Check which plans the current user is already subscribed to
    active_plan_ids = []
    if request.user.role == User.Role.CLIENT:
        active_plan_ids = list(
            RetainerSubscription.objects.filter(
                client=request.user,
                plan__creator=creator,
                status=RetainerSubscription.Status.ACTIVE,
                expires_at__gte=timezone.now()
            ).values_list('plan_id', flat=True)
        )

    return render(request, 'retainer/plans.html', {
        'creator': creator,
        'plans': plans,
        'active_plan_ids': active_plan_ids,
    })


@login_required
@ratelimit(key='user', rate='5/m', method='POST', block=True)
def subscribe_retainer_view(request, plan_id):
    """
    Client subscribes to a retainer plan via M-Pesa STK push.
    """
    if request.user.role != User.Role.CLIENT:
        messages.error(request, "Only clients can subscribe to retainer plans.")
        return redirect('home')

    plan = get_object_or_404(RetainerPlan, pk=plan_id, is_active=True)

    # Check for existing active subscription
    existing = RetainerSubscription.objects.filter(
        client=request.user,
        plan=plan,
        status=RetainerSubscription.Status.ACTIVE,
        expires_at__gte=timezone.now()
    ).first()
    if existing:
        messages.info(request, f"You already have an active subscription to '{plan.name}'.")
        return redirect('creator_retainer_plans', creator_id=plan.creator.pk)

    if request.method == 'POST':
        phone_number = request.POST.get('phone_number', '').strip()
        phone_number = phone_number.replace('+', '')
        if phone_number.startswith('0'):
            phone_number = '254' + phone_number[1:]

        try:
            from payments.providers.mpesa import MpesaService
            mpesa = MpesaService()
            response = mpesa.stk_push(
                phone_number=phone_number,
                amount=plan.monthly_rate,
                account_reference=f"Retainer-{plan.id}",
                transaction_desc=f"Ujuzi.Space Retainer: {plan.name}"
            )

            if response.get('ResponseCode') == '0':
                # Create subscription (pending confirmation — callback will activate)
                RetainerSubscription.objects.create(
                    client=request.user,
                    plan=plan,
                    status=RetainerSubscription.Status.ACTIVE,
                    expires_at=timezone.now() + timedelta(days=30),
                    payment_reference=response.get('CheckoutRequestID', ''),
                    amount_paid=plan.monthly_rate,
                )

                # Notify creator
                Notification.objects.create(
                    recipient=plan.creator.user,
                    title="New Retainer Subscriber",
                    message=f"{request.user.get_full_name() or request.user.username} "
                            f"subscribed to your '{plan.name}' plan.",
                    link=f'/creators/{plan.creator.pk}/'
                )

                messages.success(
                    request,
                    f"M-Pesa prompt sent to {phone_number}. "
                    f"Your retainer subscription to '{plan.name}' will activate upon payment."
                )
                return redirect('my_retainers')
            else:
                error_msg = response.get('ResponseDescription') or response.get('errorMessage') or str(response)
                messages.error(request, f"M-Pesa failed: {error_msg}")

        except Exception as e:
            messages.error(request, f"Payment error: {str(e)}")

    return render(request, 'retainer/subscribe.html', {
        'plan': plan,
        'creator': plan.creator,
    })


@login_required
def my_retainers_view(request):
    """
    Client's list of all their retainer subscriptions.
    """
    if request.user.role != User.Role.CLIENT:
        return redirect('dashboard')

    subscriptions = RetainerSubscription.objects.filter(
        client=request.user
    ).select_related('plan', 'plan__creator', 'plan__creator__user').order_by('-started_at')

    # Auto-expire stale subscriptions
    now = timezone.now()
    subscriptions.filter(
        status=RetainerSubscription.Status.ACTIVE,
        expires_at__lt=now
    ).update(status=RetainerSubscription.Status.EXPIRED)

    return render(request, 'retainer/my_subscriptions.html', {
        'subscriptions': subscriptions.all(),
    })


@login_required
def creator_manage_retainer_plans_view(request):
    """
    Creator creates/manages their retainer plans.
    """
    if not request.user.is_creator:
        return redirect('dashboard')

    try:
        profile = request.user.creator_profile
    except CreatorProfile.DoesNotExist:
        messages.warning(request, "Please complete your profile first.")
        return redirect('creator_profile_setup')

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'create':
            name = request.POST.get('name', '').strip()
            monthly_rate = request.POST.get('monthly_rate')
            included_hours = request.POST.get('included_hours', 1)
            description = request.POST.get('description', '').strip()
            features = request.POST.get('features', '').strip()

            if not name or not monthly_rate:
                messages.error(request, "Plan name and monthly rate are required.")
            else:
                try:
                    RetainerPlan.objects.create(
                        creator=profile,
                        name=name,
                        monthly_rate=monthly_rate,
                        included_hours=included_hours,
                        description=description,
                        features=features,
                    )
                    messages.success(request, f"Retainer plan '{name}' created successfully.")
                except Exception as e:
                    messages.error(request, f"Error creating plan: {e}")

        elif action == 'deactivate':
            plan_id = request.POST.get('plan_id')
            RetainerPlan.objects.filter(pk=plan_id, creator=profile).update(is_active=False)
            messages.success(request, "Plan deactivated.")

    plans = RetainerPlan.objects.filter(creator=profile).order_by('monthly_rate')
    return render(request, 'retainer/manage_plans.html', {
        'plans': plans,
        'profile': profile,
    })
