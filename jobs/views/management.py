import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from common.idempotency import single_flight_post
from jobs import services
from jobs.models import Job
from jobs.selectors import jobs_filter_choices
from users.models import User

logger = logging.getLogger(__name__)


def _job_form_data(post_data, *, fallback_job=None):
    return {
        "title": post_data.get("title", fallback_job.title if fallback_job else "").strip(),
        "description": post_data.get(
            "description",
            fallback_job.description if fallback_job else "",
        ).strip(),
        "job_type": post_data.get("job_type", fallback_job.job_type if fallback_job else None),
        "skill_category": post_data.get(
            "skill_category",
            fallback_job.skill_category if fallback_job else None,
        ),
        "county": post_data.get("county", fallback_job.county if fallback_job else None),
        "budget_type": post_data.get("budget_type", fallback_job.budget_type if fallback_job else None),
        "budget_min": post_data.get("budget_min"),
        "budget_max": post_data.get("budget_max"),
        "deadline": post_data.get("deadline"),
        "urgency": post_data.get("urgency") == "on",
    }


def _post_job_context():
    context = jobs_filter_choices()
    context["breadcrumbs"] = [
        {"name": "Home", "url": "/", "icon": True},
        {"name": "Jobs", "url": "/jobs/"},
        {"name": "Post a Job", "url": None},
    ]
    return context


def _edit_job_context(job):
    context = jobs_filter_choices()
    context["job"] = job
    return context


@login_required
@single_flight_post("post-job", redirect_to=lambda request: reverse("post_job"))
def post_job_view(request):
    if request.user.role != User.Role.CLIENT:
        messages.error(request, "Only clients can post jobs.")
        return redirect("jobs_list")

    if request.method == "POST":
        data = _job_form_data(request.POST)
        if not all([data["title"], data["description"], data["job_type"], data["skill_category"], data["county"]]):
            messages.error(request, "Please fill in all required fields.")
            return render(request, "jobs/post.html", _post_job_context())

        try:
            job = services.create_job(request=request, client=request.user, data=data)
        except Exception:
            logger.exception("Failed to post job for user_id=%s", request.user.id)
            messages.error(request, "An internal error occurred while posting the job. Please try again.")
            return render(request, "jobs/post.html", _post_job_context())

        messages.success(request, f"Your job '{job.title}' has been posted successfully!")
        return redirect("job_detail", job_id=job.id)

    return render(request, "jobs/post.html", _post_job_context())


@login_required
def edit_job_view(request, job_id):
    job = get_object_or_404(Job, id=job_id, client=request.user)

    if job.status != Job.Status.OPEN:
        messages.error(request, "You can only edit jobs that are still open.")
        return redirect("job_detail", job_id=job_id)

    if request.method == "POST":
        services.update_job(
            request=request,
            job=job,
            data=_job_form_data(request.POST, fallback_job=job),
        )
        messages.success(request, "Job updated successfully!")
        return redirect("job_detail", job_id=job_id)

    return render(request, "jobs/edit.html", _edit_job_context(job))


@login_required
@single_flight_post("cancel-job", redirect_to=lambda request, job_id: reverse("job_detail", args=[job_id]))
def cancel_job_view(request, job_id):
    job = get_object_or_404(Job, id=job_id, client=request.user)

    if job.status not in [Job.Status.OPEN, Job.Status.IN_PROGRESS]:
        messages.error(request, "This job cannot be cancelled.")
        return redirect("job_detail", job_id=job_id)

    if request.method == "POST":
        services.cancel_job(request=request, job=job)
        messages.success(request, "Job has been cancelled.")
        return redirect("jobs_list")

    return render(request, "jobs/confirm_cancel.html", {"job": job})


@login_required
@single_flight_post("complete-job", redirect_to=lambda request, job_id: reverse("job_detail", args=[job_id]))
def complete_job_view(request, job_id):
    job = get_object_or_404(Job, id=job_id, client=request.user)

    if job.status != Job.Status.IN_PROGRESS:
        messages.error(request, "Job must be in progress to be marked as complete.")
        return redirect("job_detail", job_id=job_id)

    services.complete_job(request=request, job=job)
    messages.success(request, "Job marked as completed! Please leave a review for the professional.")
    return redirect("review_job", job_id=job_id)


@login_required
@single_flight_post("review-job", redirect_to=lambda request, job_id: reverse("review_job", args=[job_id]))
def review_job_view(request, job_id):
    job = get_object_or_404(Job, id=job_id, client=request.user)

    if job.status != Job.Status.COMPLETED:
        messages.error(request, "You can only review completed jobs.")
        return redirect("job_detail", job_id=job.id)

    if hasattr(job, "review"):
        messages.error(request, "You have already reviewed this job.")
        return redirect("job_detail", job_id=job.id)

    if request.method == "POST":
        rating = request.POST.get("rating")
        comment = request.POST.get("comment", "").strip()

        if not rating:
            messages.error(request, "Please select a rating.")
        else:
            services.review_job(request=request, job=job, rating=rating, comment=comment)
            messages.success(request, "Thank you for your review!")
            return redirect("job_detail", job_id=job.id)

    return render(request, "jobs/review.html", {"job": job})
