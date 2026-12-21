
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from security.forms import UserReportForm
from users.models import User


@login_required
def report_user_view(request, user_id):
    """
    View for a user to report another user (e.g., Client reporting Creator, or vice versa).
    """
    reported_user = get_object_or_404(User, pk=user_id)

    # Prevent self-reporting
    if request.user.id == reported_user.id:
        messages.error(request, "You cannot report yourself.")
        return redirect('dashboard')

    if request.method == 'POST':
        form = UserReportForm(request.POST, request.FILES)
        if form.is_valid():
            report = form.save(commit=False)
            report.reporter = request.user
            report.reported_user = reported_user
            report.save()

            messages.success(request, f"Report submitted successfully against {reported_user.get_full_name()}. The admin team will investigate.")
            return redirect('dashboard')
    else:
        form = UserReportForm()

    return render(request, 'security/report_user.html', {
        'reported_user': reported_user,
        'form': form
    })
