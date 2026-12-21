from django.db.models import Count, Q

from jobs.models import Job, JobProposal, JobRejection
from profiles.models import CreatorProfile
from users.models import User


def expire_overdue_jobs():
    """Automatically mark open jobs older than 4 weeks or past their deadline as EXPIRED."""
    import datetime

    from django.utils import timezone
    now = timezone.now()
    cutoff_time = now - datetime.timedelta(weeks=4)
    today = now.date()
    Job.objects.filter(status=Job.Status.OPEN, created_at__lte=cutoff_time).update(status=Job.Status.EXPIRED)
    Job.objects.filter(status=Job.Status.OPEN, deadline__lt=today).update(status=Job.Status.EXPIRED)


def visible_jobs_for_user(user, *, scope="all"):
    expire_overdue_jobs()
    if user.role == User.Role.CLIENT:
        if scope == "mine":
            return Job.objects.filter(client=user), "mine"
        return Job.objects.filter(status=Job.Status.OPEN), "all"

    if user.is_creator:
        jobs = Job.objects.filter(status=Job.Status.OPEN)
        # Exclude jobs that this creator has rejected
        rejected_job_ids = JobRejection.objects.filter(professional=user).values_list("job_id", flat=True)
        jobs = jobs.exclude(id__in=rejected_job_ids)
        return jobs, scope

    return Job.objects.none(), scope


def jobs_board_queryset(user, params):
    jobs, client_scope = visible_jobs_for_user(user, scope=params.get("scope", "all"))
    jobs = jobs.select_related("client", "assigned_to").annotate(
        proposals_total=Count("proposals", distinct=True)
    )

    job_type = params.get("job_type")
    skill_category = params.get("skill_category")
    county = params.get("county")
    search = params.get("search", "").strip()
    min_price = params.get("min_price")
    max_price = params.get("max_price")

    if job_type:
        jobs = jobs.filter(job_type=job_type)
    if skill_category:
        jobs = jobs.filter(skill_category=skill_category)
    if county:
        jobs = jobs.filter(county=county)
    if search:
        jobs = jobs.filter(Q(title__icontains=search) | Q(description__icontains=search))
    if min_price:
        jobs = jobs.filter(budget_max__gte=min_price)
    if max_price:
        jobs = jobs.filter(budget_min__lte=max_price)

    sort_by = params.get("sort", "newest")
    if sort_by == "oldest":
        jobs = jobs.order_by("created_at")
    elif sort_by == "budget_high":
        jobs = jobs.order_by("-budget_max", "-budget_min")
    elif sort_by == "budget_low":
        jobs = jobs.order_by("budget_min", "budget_max")
    else:
        jobs = jobs.order_by("-created_at")

    return jobs, client_scope


def proposal_job_ids_for_professional(user):
    if not user.is_creator:
        return []

    return list(JobProposal.objects.filter(professional=user).values_list("job_id", flat=True))


def client_job_counts(user):
    expire_overdue_jobs()
    if user.role != User.Role.CLIENT:
        return {
            "client_total_jobs": 0,
            "client_open_jobs": 0,
            "community_open_jobs": 0,
        }

    return {
        "client_total_jobs": Job.objects.filter(client=user).count(),
        "client_open_jobs": Job.objects.filter(
            client=user,
            status=Job.Status.OPEN,
        ).count(),
        "community_open_jobs": Job.objects.filter(
            status=Job.Status.OPEN,
        )
        .exclude(client=user)
        .count(),
    }


def job_detail_for_user(job_id, user):
    job = Job.objects.select_related("client", "assigned_to").get(id=job_id)
    job.check_and_expire()
    if not job.is_visible_to(user):
        return job, False
    return job, True


def proposal_for_job_and_professional(job, user):
    if not user.is_creator:
        return None
    return JobProposal.objects.filter(job=job, professional=user).first()


def proposals_for_client_job(job, user):
    if user.role != User.Role.CLIENT or job.client != user:
        return [], 0

    proposals = list(job.proposals.select_related("professional").order_by("-created_at"))
    unseen_count = sum(1 for proposal in proposals if not proposal.viewed_by_client)
    return proposals, unseen_count


def mark_job_proposals_seen(job):
    return job.proposals.filter(viewed_by_client=False).update(viewed_by_client=True)


def jobs_filter_choices():
    return {
        "job_types": Job.JobType.choices,
        "skill_categories": CreatorProfile.Skill.choices,
        "counties": CreatorProfile.County.choices,
    }
