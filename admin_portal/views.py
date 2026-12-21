import csv
import logging
from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import user_passes_test
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django_ratelimit.decorators import ratelimit

from bookings.models import Appointment
from community.models import Answer, Question
from community.notifications import create_notification
from jobs.models import JobMilestone
from payments.models import Payout, WalletTransaction
from profiles.models import Agency, CreatorProfile
from security.audit_service import AuditService
from users.models import User

logger = logging.getLogger(__name__)


def _get_request_id(request) -> str | None:
    """Extract request_id attached by RequestIDMiddleware."""
    return getattr(request, "request_id", None)


# Security Decorator: Only Superusers
def is_admin(user):
    return user.is_authenticated and user.is_superuser

@ratelimit(key="ip", rate="5/m", block=True)
def admin_login_view(request):
    """
    Dedicated Admin Login.
    """
    if request.user.is_authenticated and request.user.is_superuser:
        return redirect('admin_dashboard')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        # Try standard username auth first
        user = authenticate(request, username=username, password=password)

        # If fail, try finding user by email
        if user is None:
            try:
                user_obj = User.objects.get(email=username)
                user = authenticate(request, username=user_obj.username, password=password)
            except (User.DoesNotExist, User.MultipleObjectsReturned):
                pass

        if user is not None:
             if user.is_superuser:
                 login(request, user)
                 logger.info(
                     "Admin login success username=%s request_id=%s",
                     username, _get_request_id(request),
                 )
                 return redirect('admin_dashboard')
             else:
                 logger.warning(
                     "Admin login denied (not superuser) username=%s request_id=%s",
                     username, _get_request_id(request),
                 )
                 messages.error(request, "Access Denied: Admins only.")
        else:
            logger.warning(
                 "Admin login failed username=%s request_id=%s",
                 username, _get_request_id(request),
            )
            messages.error(request, "Invalid credentials.")

    return render(request, 'admin/login.html')


@user_passes_test(is_admin, login_url='/portal/admin/login/')
def admin_dashboard_view(request):
    """
    Super Admin Dashboard Overview.
    """
    # Quick Stats (single aggregate per model)
    user_stats = User.objects.aggregate(
        total=Count('id'),
        creators=Count('id', filter=Q(role=User.Role.CREATOR)),
        clients=Count('id', filter=Q(role=User.Role.CLIENT)),
    )
    total_users = user_stats['total']
    total_creators = user_stats['creators']
    total_clients = user_stats['clients']

    # Activity Stats
    appointment_stats = Appointment.objects.aggregate(
        completed=Count('id', filter=Q(status=Appointment.Status.COMPLETED)),
        pending=Count('id', filter=Q(status=Appointment.Status.PENDING)),
    )
    completed_appointments = appointment_stats['completed']
    pending_appointments = appointment_stats['pending']

    total_questions = Question.objects.count()
    total_answers = Answer.objects.count()

    # Pending Actions
    pending_payouts = Payout.objects.filter(status=Payout.Status.PENDING).count()
    pending_agencies = Agency.objects.filter(is_verified=False).count()
    pending_verifications = CreatorProfile.objects.filter(
        background_check_status__in=[
            CreatorProfile.BackgroundCheckStatus.PENDING,
            CreatorProfile.BackgroundCheckStatus.IN_PROGRESS,
        ]
    ).count()

    # Recent Signups
    recent_users = User.objects.order_by('-date_joined')[:5]

    context = {
        'total_users': total_users,
        'total_creators': total_creators,
        'total_clients': total_clients,
        'completed_appointments': completed_appointments,
        'pending_appointments': pending_appointments,
        'total_questions': total_questions,
        'total_answers': total_answers,
        'pending_payouts': pending_payouts,
        'pending_agencies': pending_agencies,
        'pending_verifications': pending_verifications,
        'recent_users': recent_users,
    }
    return render(request, 'admin/dashboard.html', context)


@user_passes_test(is_admin, login_url='/portal/admin/login/')
def admin_payouts_view(request):
    """
    List and manage payouts.
    """
    payouts = Payout.objects.select_related('creator', 'creator__user').order_by('-created_at')

    # Handle Actions
    if request.method == 'POST':
        payout_id = request.POST.get('payout_id')
        action = request.POST.get('action')
        payout = get_object_or_404(Payout, id=payout_id)

        if payout.status == Payout.Status.PENDING:
            if action == 'approve':
                payout.status = Payout.Status.PROCESSED
                payout.save()
                messages.success(request, f"Payout of KES {payout.amount} approved.")
                logger.info(
                    "Admin payout approved id=%s amount=%s request_id=%s",
                    payout_id, payout.amount, _get_request_id(request),
                )
                # TODO: Trigger real M-Pesa B2C payment here

            elif action == 'reject':
                payout.status = Payout.Status.REJECTED
                payout.save()
                logger.info(
                    "Admin payout rejected id=%s amount=%s request_id=%s",
                    payout_id, payout.amount, _get_request_id(request),
                )
                messages.warning(request, "Payout rejected. Funds returned to wallet.")

        return redirect('admin_payouts')

    return render(request, 'admin/payouts.html', {'payouts': payouts})


@user_passes_test(is_admin, login_url='/portal/admin/login/')
def admin_users_view(request):
    """
    List and manage users.
    """
    users = User.objects.all().order_by('-date_joined')

    # Filter by role
    role = request.GET.get('role')
    if role == 'creator':
        users = users.filter(role='CREATOR')
    elif role == 'client':
        users = users.filter(role='CLIENT')

    # Search
    search = request.GET.get('q', '').strip()
    if search:
        users = users.filter(
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search) |
            Q(email__icontains=search)
        )

    user_stats = User.objects.aggregate(
        total=Count('id'),
        creators=Count('id', filter=Q(role='CREATOR')),
        clients=Count('id', filter=Q(role='CLIENT')),
    )
    context = {
        'users': users[:50],  # Limit to 50 for performance
        'total_users': user_stats['total'],
        'total_creators': user_stats['creators'],
        'total_clients': user_stats['clients'],
        'current_role': role,
        'search_query': search,
    }
    return render(request, 'admin/users.html', context)


@user_passes_test(is_admin, login_url='/portal/admin/login/')
def admin_agencies_view(request):
    """
    Manage agency applications.
    """
    agencies = Agency.objects.all().order_by('-created_at')

    # Handle approve/reject actions
    if request.method == 'POST':
        agency_id = request.POST.get('agency_id')
        action = request.POST.get('action')
        agency = get_object_or_404(Agency, id=agency_id)

        if action == 'approve':
            agency.is_verified = True
            agency.save()
            logger.info(
                "Admin agency approved id=%s name=%s request_id=%s",
                agency_id, agency.name, _get_request_id(request),
            )
            messages.success(request, f"'{agency.name}' has been verified.")
        elif action == 'reject':
            logger.info(
                "Admin agency rejected id=%s name=%s request_id=%s",
                agency_id, agency.name, _get_request_id(request),
            )
            agency.delete()
            messages.warning(request, f"'{agency.name}' application rejected and removed.")

        return redirect('admin_agencies')

    # Filter by status
    status = request.GET.get('status')
    if status == 'pending':
        agencies = agencies.filter(is_verified=False)
    elif status == 'verified':
        agencies = agencies.filter(is_verified=True)

    context = {
        'agencies': agencies,
        'total_agencies': Agency.objects.count(),
        'pending_agencies': Agency.objects.filter(is_verified=False).count(),
        'verified_agencies': Agency.objects.filter(is_verified=True).count(),
        'current_status': status,
    }
    return render(request, 'admin/agencies.html', context)


@user_passes_test(is_admin, login_url='/portal/admin/login/')
def admin_verifications_view(request):
    """
    Manual identity/background verification queue for creators.

    Administrators review uploaded credentials (police clearance, law degree)
    and approve or reject each profile. Every decision is audit-logged and the
    professional is notified in-app.
    """
    if request.method == 'POST':
        profile_id = request.POST.get('profile_id')
        action = request.POST.get('action')
        notes = request.POST.get('notes', '').strip()
        profile = get_object_or_404(CreatorProfile.objects.select_related('user'), id=profile_id)
        display_name = profile.user.get_full_name() or profile.user.username

        if action == 'approve':
            profile.background_check_status = CreatorProfile.BackgroundCheckStatus.VERIFIED
            profile.is_verified = True
            profile.background_check_notes = notes
            profile.save(update_fields=['background_check_status', 'is_verified', 'background_check_notes'])
            AuditService.log_action(
                request=request,
                action='background_check_approved',
                resource_type='CreatorProfile',
                resource_id=profile.id,
                details={'notes': notes},
            )
            create_notification(
                profile.user,
                "Verification approved",
                "Your identity verification is complete. Your profile now shows as verified.",
                link='/dashboard/',
            )
            logger.info(
                "Admin verification approved profile=%s request_id=%s",
                profile_id, _get_request_id(request),
            )
            messages.success(request, f"{display_name} has been verified.")

        elif action == 'reject':
            if not notes:
                messages.error(request, "A reason is required when rejecting a verification.")
                return redirect('admin_verifications')
            profile.background_check_status = CreatorProfile.BackgroundCheckStatus.FAILED
            profile.is_verified = False
            profile.background_check_notes = notes
            profile.save(update_fields=['background_check_status', 'is_verified', 'background_check_notes'])
            AuditService.log_action(
                request=request,
                action='background_check_rejected',
                resource_type='CreatorProfile',
                resource_id=profile.id,
                details={'notes': notes},
                level='warning',
            )
            create_notification(
                profile.user,
                "Verification rejected",
                f"Your identity verification was not approved: {notes} "
                "You can update your documents and request another review.",
                link='/dashboard/',
            )
            logger.warning(
                "Admin verification rejected profile=%s request_id=%s",
                profile_id, _get_request_id(request),
            )
            messages.warning(request, f"Verification for {display_name} rejected.")

        return redirect('admin_verifications')

    status = request.GET.get('status', 'pending')
    profiles = CreatorProfile.objects.select_related('user').order_by('-created_at')
    pending_statuses = [
        CreatorProfile.BackgroundCheckStatus.PENDING,
        CreatorProfile.BackgroundCheckStatus.IN_PROGRESS,
    ]
    if status == 'pending':
        profiles = profiles.filter(background_check_status__in=pending_statuses)
    elif status == 'verified':
        profiles = profiles.filter(background_check_status=CreatorProfile.BackgroundCheckStatus.VERIFIED)
    elif status == 'failed':
        profiles = profiles.filter(background_check_status=CreatorProfile.BackgroundCheckStatus.FAILED)

    context = {
        'profiles': profiles[:50],
        'pending_count': CreatorProfile.objects.filter(background_check_status__in=pending_statuses).count(),
        'verified_count': CreatorProfile.objects.filter(
            background_check_status=CreatorProfile.BackgroundCheckStatus.VERIFIED
        ).count(),
        'failed_count': CreatorProfile.objects.filter(
            background_check_status=CreatorProfile.BackgroundCheckStatus.FAILED
        ).count(),
        'current_status': status,
    }
    return render(request, 'admin/verifications.html', context)


@user_passes_test(is_admin, login_url='/portal/admin/login/')
def admin_analytics_view(request):
    """
    Analytics dashboard with growth charts.
    """
    from datetime import timedelta

    from django.db.models.functions import TruncDate
    from django.utils import timezone

    # Get date range (last 30 days)
    end_date = timezone.now().date()
    start_date = end_date - timedelta(days=30)

    # User registrations by day
    user_registrations = (
        User.objects.filter(date_joined__date__gte=start_date)
        .annotate(date=TruncDate('date_joined'))
        .values('date')
        .annotate(count=Count('id'))
        .order_by('date')
    )

    # Appointments by day (use 'date' field, not 'created_at')
    appointment_data = (
        Appointment.objects.filter(date__gte=start_date)
        .values('date')
        .annotate(count=Count('id'))
        .order_by('date')
    )

    # Role distribution
    role_distribution = {
        'creators': User.objects.filter(role=User.Role.CREATOR).count(),
        'agency_admins': User.objects.filter(role=User.Role.AGENCY_ADMIN).count(),
        'clients': User.objects.filter(role='CLIENT').count(),
    }

    # Platform stats
    total_appointments = Appointment.objects.count()
    completed_appointments = Appointment.objects.filter(status='COMPLETED').count()

    context = {
        'user_registrations': list(user_registrations),
        'appointment_data': list(appointment_data),
        'role_distribution': role_distribution,
        'total_appointments': total_appointments,
        'completed_appointments': completed_appointments,
        'total_users': User.objects.count(),
        'total_questions': Question.objects.count(),
        'total_answers': Answer.objects.count(),
    }
    return render(request, 'admin/analytics.html', context)


@user_passes_test(is_admin, login_url='/portal/admin/login/')
def admin_appointments_view(request):
    """
    View all appointments on the platform.
    """
    appointments = Appointment.objects.select_related('client', 'creator', 'creator__user').order_by('-created_at')

    # Filter by status
    status = request.GET.get('status')
    if status:
        appointments = appointments.filter(status=status.upper())

    status_counts = Appointment.objects.aggregate(
        total=Count('id'),
        pending=Count('id', filter=Q(status=Appointment.Status.PENDING)),
        confirmed=Count('id', filter=Q(status=Appointment.Status.CONFIRMED)),
        completed=Count('id', filter=Q(status=Appointment.Status.COMPLETED)),
    )

    context = {
        'appointments': appointments[:50],
        'total_appointments': status_counts['total'],
        'pending_count': status_counts['pending'],
        'confirmed_count': status_counts['confirmed'],
        'completed_count': status_counts['completed'],
        'current_status': status,
    }
    return render(request, 'admin/appointments.html', context)


@user_passes_test(is_admin, login_url='/portal/admin/login/')
def escrow_dashboard_view(request):
    """
    Admin Escrow & Financial Dashboard.
    Aggregates escrow balances, fee revenue, disputes, and shows recent activity.
    """
    # Date range filter (optional)
    end_date = timezone.now().date()
    start_date = end_date - timedelta(days=30)
    try:
        # Allow custom ranges via GET params (YYYY-MM-DD)
        sd = request.GET.get('start')
        ed = request.GET.get('end')
        if sd and ed:
            start_date = timezone.datetime.fromisoformat(sd).date()
            end_date = timezone.datetime.fromisoformat(ed).date()
    except Exception:
        # Ignore parse errors and fallback to defaults
        start_date = end_date - timedelta(days=30)

    # Filters from GET
    status_filter = request.GET.get('status')
    creator_id = request.GET.get('creator')
    export = request.GET.get('export')

    # Financial Metrics
    total_escrow = JobMilestone.objects.filter(
        status__in=[JobMilestone.Status.FUNDED, JobMilestone.Status.SUBMITTED]
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    total_fees = WalletTransaction.objects.filter(
        transaction_type=WalletTransaction.TransactionType.FEE
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    released_count = JobMilestone.objects.filter(status=JobMilestone.Status.RELEASED).count()
    disputed_count = JobMilestone.objects.filter(status=JobMilestone.Status.DISPUTED).count()


    # Status breakdown
    status_breakdown = JobMilestone.objects.values('status').annotate(count=Count('id'))

    # Base queryset for active milestones
    milestone_qs = JobMilestone.objects.filter(
        status__in=[JobMilestone.Status.PENDING, JobMilestone.Status.FUNDED, JobMilestone.Status.SUBMITTED]
    ).select_related('job__assigned_to', 'job__client')

    if status_filter:
        milestone_qs = milestone_qs.filter(status=status_filter)
    if creator_id:
        milestone_qs = milestone_qs.filter(job__assigned_to_id=creator_id)

    # Pagination for milestones
    page = request.GET.get('page', 1)
    paginator = Paginator(milestone_qs.order_by('-created_at'), 20)
    try:
        milestones_page = paginator.page(page)
    except (PageNotAnInteger, EmptyPage):
        milestones_page = paginator.page(1)

    # Recent transactions within date range
    transactions = WalletTransaction.objects.filter(
        created_at__date__gte=start_date,
        created_at__date__lte=end_date
    ).select_related('wallet__user').order_by('-created_at')[:200]

    # Revenue by day for small chart
    from django.db.models.functions import TruncDate
    revenue_by_date_qs = WalletTransaction.objects.filter(
        transaction_type=WalletTransaction.TransactionType.EARNING,
        created_at__date__gte=start_date,
        created_at__date__lte=end_date
    ).annotate(day=TruncDate('created_at')).values('day').annotate(total=Sum('amount')).order_by('day')

    revenue_by_date = [(r['day'].isoformat(), float(r['total'] or 0)) for r in revenue_by_date_qs]

    # Top creators by earned (simple aggregation)
    creators = User.objects.filter(role=User.Role.CREATOR).annotate(
        total_earned=Sum('wallet__transactions__amount', filter=Q(wallet__transactions__transaction_type=WalletTransaction.TransactionType.EARNING))
    ).order_by('-total_earned')[:10]

    # CSV export handling
    if export == 'csv':
        logger.info(
            "Admin escrow CSV export milestones start=%s end=%s request_id=%s",
            start_date, end_date, _get_request_id(request),
        )
        # stream active milestones to CSV
        resp = HttpResponse(content_type='text/csv')
        resp['Content-Disposition'] = f'attachment; filename="escrow_milestones_{start_date}_{end_date}.csv"'
        writer = csv.writer(resp)
        writer.writerow(['Milestone ID', 'Job', 'Creator', 'Amount', 'Status', 'Due Date', 'Created At'])
        for m in milestone_qs.order_by('-created_at'):
            writer.writerow([m.id, m.job.title, m.job.assigned_to.get_full_name() if m.job.assigned_to else '', str(m.amount), m.status, m.due_date, m.created_at])
        return resp

    if export == 'transactions_csv':
        logger.info(
            "Admin escrow CSV export transactions start=%s end=%s request_id=%s",
            start_date, end_date, _get_request_id(request),
        )
        # stream transactions to CSV
        resp = HttpResponse(content_type='text/csv')
        resp['Content-Disposition'] = f'attachment; filename="escrow_transactions_{start_date}_{end_date}.csv"'
        writer = csv.writer(resp)
        writer.writerow(['Date', 'Type', 'Amount', 'Wallet Owner', 'Reference'])
        all_transactions = WalletTransaction.objects.filter(
            created_at__date__gte=start_date,
            created_at__date__lte=end_date
        ).select_related('wallet__user').order_by('-created_at')
        for t in all_transactions:
            writer.writerow([t.created_at, t.get_transaction_type_display(), str(t.amount), t.wallet.user.get_full_name(), t.reference])
        return resp

    context = {
        'total_escrow': total_escrow,
        'total_fees': total_fees,
        'released_count': released_count,
        'disputed_count': disputed_count,
        'status_breakdown': list(status_breakdown),
        'milestones': milestones_page,
        'transactions': transactions[:15],
        'creators': creators,
        'start_date': start_date,
        'end_date': end_date,
        'revenue_by_date': revenue_by_date,
        'pending_payouts': Payout.objects.filter(status=Payout.Status.PENDING).count(),
    }
    return render(request, 'admin/escrow_dashboard.html', context)


@user_passes_test(is_admin, login_url='/portal/admin/login/')
def escrow_milestone_action_view(request):
    """
    Handle admin actions on milestones (reminder, flag, mark submitted).
    Expects POST with 'milestone_id' and 'action' params.
    """
    if request.method == 'POST':
        milestone_id = request.POST.get('milestone_id')
        action = request.POST.get('action')

        try:
            milestone = JobMilestone.objects.get(id=milestone_id)
        except JobMilestone.DoesNotExist:
            logger.warning(
                "Admin milestone not found id=%s request_id=%s",
                milestone_id, _get_request_id(request),
            )
            messages.error(request, 'Milestone not found.')
            return redirect('escrow_dashboard')

        request_id = _get_request_id(request)

        if action == 'send_reminder':
            # Send email reminder to relevant party
            from django.conf import settings
            from django.core.mail import send_mail

            if milestone.status == JobMilestone.Status.PENDING:
                # Remind client to fund
                subject = f'Reminder: Fund Milestone "{milestone.title}"'
                message = f'Please fund the milestone "{milestone.title}" for job "{milestone.job.title}".\nAmount: KES {milestone.amount}'
                send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [milestone.job.client.email], fail_silently=True)
                logger.info(
                    "Admin milestone reminder sent (pending) milestone=%s request_id=%s",
                    milestone_id, request_id,
                )
                messages.success(request, f'Reminder sent to {milestone.job.client.get_full_name()}.')
            elif milestone.status == JobMilestone.Status.FUNDED:
                # Remind creator to start work
                subject = f'Work Ready: "{milestone.title}" is now funded'
                message = f'The milestone "{milestone.title}" has been funded. You can now begin work on the deliverables.'
                send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [milestone.job.assigned_to.email], fail_silently=True)
                logger.info(
                    "Admin milestone reminder sent (funded) milestone=%s request_id=%s",
                    milestone_id, request_id,
                )
                messages.success(request, f'Reminder sent to {milestone.job.assigned_to.get_full_name()}.')
            elif milestone.status == JobMilestone.Status.SUBMITTED:
                # Remind client to review
                subject = f'Work Submitted: "{milestone.title}" awaits your approval'
                message = f'The creator has submitted work for "{milestone.title}". Please review and release funds if satisfied.'
                send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [milestone.job.client.email], fail_silently=True)
                logger.info(
                    "Admin milestone reminder sent (submitted) milestone=%s request_id=%s",
                    milestone_id, request_id,
                )
                messages.success(request, f'Reminder sent to {milestone.job.client.get_full_name()}.')

        elif action == 'flag_dispute':
            # Mark as disputed
            milestone.status = JobMilestone.Status.DISPUTED
            milestone.save()
            logger.warning(
                "Admin milestone flagged disputed milestone=%s request_id=%s",
                milestone_id, request_id,
            )
            messages.warning(request, f'Milestone "{milestone.title}" flagged as disputed. Manual review required.')

        elif action == 'mark_submitted':
            # Admin override: mark as submitted (if funded)
            if milestone.status == JobMilestone.Status.FUNDED:
                milestone.status = JobMilestone.Status.SUBMITTED
                milestone.save()
                logger.info(
                    "Admin milestone override submitted milestone=%s request_id=%s",
                    milestone_id, request_id,
                )
                messages.success(request, f'Milestone "{milestone.title}" marked as submitted.')
            else:
                logger.warning(
                    "Admin milestone override failed (not FUNDED) milestone=%s request_id=%s",
                    milestone_id, request_id,
                )
                messages.error(request, 'Only FUNDED milestones can be marked as submitted by admin.')

    return redirect('escrow_dashboard')

@user_passes_test(is_admin, login_url='/portal/admin/login/')
def admin_reports_view(request):
    """
    Manage user reports (scams, disputes, etc).
    """
    from security.models import UserReport

    reports = UserReport.objects.select_related('reporter', 'reported_user').order_by('-created_at')

    # Filtering
    status = request.GET.get('status')
    if status:
        reports = reports.filter(status=status.upper())

    category = request.GET.get('category')
    if category:
        reports = reports.filter(category=category.upper())

    # Actions
    if request.method == 'POST':
        report_id = request.POST.get('report_id')
        action = request.POST.get('action')
        admin_note = request.POST.get('admin_notes', '')

        report = get_object_or_404(UserReport, id=report_id)

        if action == 'investigate':
            report.status = UserReport.Status.INVESTIGATING
            logger.info(
                "Admin report investigated id=%s request_id=%s",
                report_id, _get_request_id(request),
            )
            messages.info(request, f"Report #{report.id} marked as Under Investigation.")
        elif action == 'resolve':
            report.status = UserReport.Status.RESOLVED
            logger.info(
                "Admin report resolved id=%s request_id=%s",
                report_id, _get_request_id(request),
            )
            messages.success(request, f"Report #{report.id} marked as Resolved.")
        elif action == 'dismiss':
            report.status = UserReport.Status.DISMISSED
            logger.info(
                "Admin report dismissed id=%s request_id=%s",
                report_id, _get_request_id(request),
            )
            messages.warning(request, f"Report #{report.id} dismissed.")

        if admin_note:
            report.admin_notes = admin_note

        report.save()
        return redirect('admin_reports')

    context = {
        'reports': reports,
        'total_reports': UserReport.objects.count(),
        'pending_reports': UserReport.objects.filter(status=UserReport.Status.PENDING).count(),
        'current_status': status,
        'current_category': category
    }
    return render(request, 'admin/reports.html', context)


