import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit

from common.idempotency import single_flight_post
from jobs.models import JobMilestone, Job
from payments.forms import MilestoneActionForm, MilestoneCreateForm, MilestoneFundForm
from payments.selectors import (
    can_view_job_milestones,
    job_for_milestones,
    milestone_for_action,
)
from payments.services import (
    create_milestone,
    release_milestone_funds,
    request_milestone_release,
)
from security.decorators import sensitive_action_required

logger = logging.getLogger(__name__)


def _milestone_redirect(request, milestone_id):
    try:
        job_id = JobMilestone.objects.only("job_id").get(pk=milestone_id).job_id
    except JobMilestone.DoesNotExist:
        return reverse("jobs_list")
    return reverse("job_milestones", args=[job_id])


@login_required
def job_milestones_view(request, job_id):
    try:
        job = job_for_milestones(job_id)
    except Job.DoesNotExist as exc:
        raise Http404("No Job matches the given query.") from exc

    if not can_view_job_milestones(request.user, job):
        messages.error(request, "Access denied.")
        return redirect("dashboard")

    if request.method == "POST":
        if request.user != job.client:
            messages.error(request, "Only the client can create milestones.")
        else:
            form = MilestoneCreateForm(request.POST)
            if form.is_valid():
                create_milestone(job=job, data=form.cleaned_data)
                messages.success(request, "Milestone added successfully!")
                return redirect("job_milestones", job_id=job.id)
            messages.error(request, "Check the milestone details and try again.")

    context = {
        "job": job,
        "is_client": request.user == job.client,
        "is_assigned_creator": request.user == job.assigned_to,
        "milestone_form": MilestoneCreateForm(),
    }
    return render(request, "jobs/milestones.html", context)


@login_required
@sensitive_action_required
@require_POST
@ratelimit(key="user", rate="5/m", method="POST", block=True)
@single_flight_post("fund-milestone", redirect_to=_milestone_redirect)
def fund_milestone_view(request, milestone_id):
    milestone = get_object_or_404(JobMilestone, pk=milestone_id)

    if request.user != milestone.job.client:
        messages.error(request, "Only the job client can fund milestones.")
        return redirect("job_detail", job_id=milestone.job.id)

    if milestone.status != JobMilestone.Status.PENDING:
        messages.error(request, f"This milestone is {milestone.get_status_display()}.")
        return redirect("job_milestones", job_id=milestone.job.id)

    try:
        from payments.providers.mpesa import MpesaService

        mpesa = MpesaService()
        fallback_phone = getattr(request.user, "phone", None)
        if not fallback_phone and hasattr(request.user, "creator_profile"):
            fallback_phone = request.user.creator_profile.phone

        form = MilestoneFundForm(request.POST, fallback_phone=fallback_phone)
        if not form.is_valid():
            messages.error(request, form.errors.get("phone_number", ["Enter a valid M-Pesa number."])[0])
            return redirect("job_milestones", job_id=milestone.job.id)

        try:
            response = mpesa.stk_push(form.cleaned_data["phone_number"], milestone.amount)
            logger.info(
                "M-Pesa STK Push accepted for milestone %s: %s",
                milestone.id,
                response.get("CheckoutRequestID") if response else None,
            )
            if not response or response.get("ResponseCode") != "0":
                messages.error(request, f"Failed to initiate payment: {response}")
                return redirect("job_milestones", job_id=milestone.job.id)
        except Exception as exc:
            messages.error(request, f"Failed to initiate payment: {str(exc)}")
            return redirect("job_milestones", job_id=milestone.job.id)

        messages.success(
            request,
            "Payment prompt sent. The milestone will be marked funded only after M-Pesa confirms receipt.",
        )
    except ValidationError as exc:
        messages.error(request, f"Funding failed: {str(exc)}")

    return redirect("job_milestones", job_id=milestone.job.id)


@login_required
@sensitive_action_required
@require_POST
@ratelimit(key="user", rate="5/m", method="POST", block=True)
@single_flight_post("request-milestone-release", redirect_to=_milestone_redirect)
def request_release_view(request, milestone_id):
    try:
        milestone = milestone_for_action(milestone_id)
    except JobMilestone.DoesNotExist as exc:
        raise Http404("No JobMilestone matches the given query.") from exc

    if request.user != milestone.job.assigned_to:
        messages.error(request, "Only the assigned creator can request release.")
        return redirect("job_detail", job_id=milestone.job.id)

    form = MilestoneActionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Invalid release request.")
        return redirect("job_milestones", job_id=milestone.job.id)

    try:
        request_milestone_release(milestone=milestone, user=request.user)
        messages.success(request, "Work submitted! Awaiting client approval.")
    except ValidationError as exc:
        messages.error(request, f"Error: {str(exc)}")

    return redirect("job_milestones", job_id=milestone.job.id)


@login_required
@sensitive_action_required
@require_POST
@ratelimit(key="user", rate="5/m", method="POST", block=True)
@single_flight_post("release-milestone-funds", redirect_to=_milestone_redirect)
def release_funds_view(request, milestone_id):
    try:
        milestone = milestone_for_action(milestone_id)
    except JobMilestone.DoesNotExist as exc:
        raise Http404("No JobMilestone matches the given query.") from exc

    if request.user != milestone.job.client:
        messages.error(request, "Only the job client can release funds.")
        return redirect("job_detail", job_id=milestone.job.id)

    form = MilestoneActionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Invalid release request.")
        return redirect("job_milestones", job_id=milestone.job.id)

    try:
        net_amount = release_milestone_funds(milestone=milestone, user=request.user)
        messages.success(request, f"Funds released! Creator receives KES {net_amount:,.2f}")
    except ValidationError as exc:
        messages.error(request, f"Release failed: {str(exc)}")

    return redirect("job_milestones", job_id=milestone.job.id)
