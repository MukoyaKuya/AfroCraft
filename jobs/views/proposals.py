import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from jobs import services
from jobs.models import JobProposal, Job

logger = logging.getLogger(__name__)


@login_required
@require_POST
def submit_proposal_view(request, job_id):
    job = get_object_or_404(Job, id=job_id)
    user = request.user

    if not user.is_creator:
        messages.error(request, "Only creators can submit proposals.")
        return redirect("job_detail", job_id=job_id)

    if not job.is_visible_to(user):
        messages.error(request, "You don't have permission to submit a proposal for this job.")
        return redirect("jobs_list")

    if job.status != Job.Status.OPEN:
        messages.error(request, "This job is no longer accepting proposals.")
        return redirect("job_detail", job_id=job_id)

    if JobProposal.objects.filter(job=job, professional=user).exists():
        messages.warning(request, "You have already submitted a proposal for this job.")
        return redirect("job_detail", job_id=job_id)

    if request.method == "POST":
        cover_letter = request.POST.get("cover_letter", "").strip()
        proposed_rate = request.POST.get("proposed_rate")
        rate_type = request.POST.get("rate_type")
        estimated_duration = request.POST.get("estimated_duration", "").strip()

        if not all([cover_letter, proposed_rate, estimated_duration]):
            messages.error(request, "Please fill in all required fields.")
            return redirect("job_detail", job_id=job_id)

        services.submit_proposal(
            request=request,
            job=job,
            professional=user,
            cover_letter=cover_letter,
            proposed_rate=proposed_rate,
            rate_type=rate_type,
            estimated_duration=estimated_duration,
        )
        messages.success(request, "Your proposal has been submitted successfully!")

    return redirect("job_detail", job_id=job_id)


@login_required
def manage_proposal_view(request, proposal_id, action):
    proposal = get_object_or_404(
        JobProposal.objects.select_related("job", "professional"),
        id=proposal_id,
        job__client=request.user,
    )
    job = proposal.job

    if action == "accept":
        services.accept_proposal(request=request, proposal=proposal)
        messages.success(request, f"You have accepted {proposal.professional.get_full_name()}'s proposal!")
    elif action == "reject":
        services.reject_proposal(request=request, proposal=proposal)
        messages.info(request, "Proposal has been rejected.")
    elif action == "shortlist":
        services.shortlist_proposal(request=request, proposal=proposal)
        messages.success(request, "Proposal has been shortlisted.")

    return redirect("job_detail", job_id=job.id)


@login_required
def withdraw_proposal_view(request, proposal_id):
    proposal = get_object_or_404(
        JobProposal.objects.select_related("job", "job__client", "professional"),
        id=proposal_id,
        professional=request.user,
    )

    if proposal.status not in [JobProposal.Status.PENDING, JobProposal.Status.SHORTLISTED]:
        messages.error(request, "You can only withdraw pending or shortlisted proposals.")
        return redirect("job_detail", job_id=proposal.job.id)

    if request.method == "POST":
        services.withdraw_proposal(request=request, proposal=proposal)
        messages.success(request, "Your proposal has been withdrawn.")
        return redirect("my_proposals")

    return render(request, "jobs/confirm_withdraw.html", {"proposal": proposal})


@login_required
def my_proposals_view(request):
    if not request.user.is_creator:
        messages.error(request, "This page is for creators only.")
        return redirect("dashboard")

    status_filter = request.GET.get("status")
    proposals = JobProposal.objects.filter(professional=request.user).select_related(
        "job",
        "job__client",
    ).order_by("-created_at")
    if status_filter:
        proposals = proposals.filter(status=status_filter)

    return render(
        request,
        "jobs/my_proposals.html",
        {
            "proposals": proposals,
            "statuses": JobProposal.Status.choices,
            "selected_status": status_filter,
        },
    )


@login_required
@require_http_methods(["POST"])
def reject_job_view(request, job_id):
    """
    AJAX endpoint to record when a Creator rejects a job from the job board.
    Returns JSON response for AJAX calls.
    """
    try:
        if not request.user.is_creator:
            logger.warning(f"Non-creator user {request.user.id} tried to reject job {job_id}")
            return JsonResponse({"error": "Only creators can reject jobs."}, status=403)

        job = get_object_or_404(Job, id=job_id)

        if not job.is_visible_to(request.user):
            logger.warning(f"User {request.user.id} tried to reject job {job_id} they can't access")
            return JsonResponse({"error": "You don't have permission to view this job."}, status=403)

        services.reject_job(
            request=request,
            job=job,
            professional=request.user,
        )
        logger.info(f"User {request.user.id} successfully rejected job {job_id}")
        return JsonResponse({"success": True, "message": "Job rejected successfully."})
    
    except Job.DoesNotExist:
        logger.error(f"Job {job_id} not found for rejection by user {request.user.id}")
        return JsonResponse({"error": "Job not found."}, status=404)
    
    except Exception as e:
        logger.exception(f"Error rejecting job {job_id} for user {request.user.id}: {str(e)}")
        return JsonResponse({"error": "An unexpected error occurred while rejecting the job."}, status=500)
