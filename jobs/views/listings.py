import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from community.models import Notification
from jobs.models import Job
from jobs.selectors import (
    client_job_counts,
    job_detail_for_user,
    jobs_board_queryset,
    jobs_filter_choices,
    mark_job_proposals_seen,
    proposal_for_job_and_professional,
    proposal_job_ids_for_professional,
    proposals_for_client_job,
)
from users.models import User
from workrooms.selectors import active_workroom_for_job

logger = logging.getLogger(__name__)


def careers_view(request):
    """
    Careers page listing active internal jobs and (future) external jobs.
    Only shows jobs with future deadlines.
    """
    from jobs.models import ExternalJob, PlatformJob

    now = timezone.now().date()

    ujuzi_jobs = PlatformJob.objects.filter(
        Q(deadline__gte=now) | Q(deadline__isnull=True),
        is_active=True
    ).order_by('deadline', '-created_at')

    active_external = ExternalJob.objects.filter(
        Q(deadline__gte=now) | Q(deadline__isnull=True)
    ).order_by('deadline', '-posted_at')

    context = {
        'internal_jobs': ujuzi_jobs,
        'external_jobs': active_external,
        'has_internal': ujuzi_jobs.exists(),
        'has_external': active_external.exists(),
        'has_any_jobs': ujuzi_jobs.exists() or active_external.exists()
    }
    return render(request, 'jobs/careers.html', context)


def apply_job_view(request, job_id):
    """
    View to handle job applications for a specific PlatformJob.
    """
    from jobs.forms import JobApplicationForm
    from jobs.models import PlatformJob

    job = get_object_or_404(PlatformJob, pk=job_id, is_active=True)

    if request.method == 'POST':
        form = JobApplicationForm(request.POST, request.FILES)
        if form.is_valid():
            application = form.save(commit=False)
            application.job = job
            application.save()
            messages.success(request, f"Application for {job.title} submitted successfully! We will contact you soon.")
            return redirect('careers')
    else:
        form = JobApplicationForm()

    return render(request, 'jobs/apply_job.html', {'job': job, 'form': form})


@login_required
def jobs_list_view(request):
    jobs, client_scope = jobs_board_queryset(request.user, request.GET)
    paginator = Paginator(jobs, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "jobs": page_obj,
        "my_proposal_job_ids": proposal_job_ids_for_professional(request.user),
        "selected_job_type": request.GET.get("job_type"),
        "selected_skill_category": request.GET.get("skill_category"),
        "selected_county": request.GET.get("county"),
        "search_query": request.GET.get("search", "").strip(),
        "sort_by": request.GET.get("sort", "newest"),
        "min_price": request.GET.get("min_price"),
        "max_price": request.GET.get("max_price"),
        "client_scope": client_scope,
        "breadcrumbs": [
            {"name": "Home", "url": "/", "icon": True},
            {"name": "My Jobs" if request.user.role == User.Role.CLIENT else "Jobs", "url": None},
        ],
    }
    context.update(jobs_filter_choices())
    context.update(client_job_counts(request.user))
    return render(request, "jobs/list.html", context)


@login_required
def job_detail_view(request, job_id):
    try:
        job, can_view = job_detail_for_user(job_id, request.user)
    except Job.DoesNotExist as exc:
        raise Http404("No Job matches the given query.") from exc

    if not can_view:
        messages.error(request, "You don't have permission to view this job.")
        return redirect("jobs_list")

    # Mark related notifications as read for creators viewing the job
    if request.user.is_creator:
        Notification.objects.filter(
            recipient=request.user,
            link=f"/jobs/{job_id}/",
            is_read=False,
        ).update(is_read=True)

    if request.GET.get("ack_proposals"):
        mark_job_proposals_seen(job)
        url = reverse("job_detail", kwargs={"job_id": job_id}) + "#job-proposals"
        return HttpResponseRedirect(url)

    proposals, unseen_proposals_count = proposals_for_client_job(job, request.user)

    workroom = None
    if request.user == job.client or request.user == job.assigned_to:
        workroom = active_workroom_for_job(job)

    context = {
        "job": job,
        "existing_proposal": proposal_for_job_and_professional(job, request.user),
        "proposals": proposals,
        "unseen_proposals_count": unseen_proposals_count,
        "workroom": workroom,
        "is_owner": request.user.role == User.Role.CLIENT and job.client == request.user,
        "breadcrumbs": [
            {"name": "Home", "url": "/", "icon": True},
            {"name": "Jobs", "url": "/jobs/"},
            {
                "name": job.title[:30] + "..." if len(job.title) > 30 else job.title,
                "url": None,
            },
        ],
    }
    return render(request, "jobs/detail.html", context)
