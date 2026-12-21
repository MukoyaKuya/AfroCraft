from jobs.models import Job, JobMilestone
from payments.models import Payment


def payments_for_client(user):
    return (
        Payment.objects.filter(appointment__client=user)
        .select_related("appointment", "appointment__creator", "appointment__creator__user")
        .order_by("-created_at")
    )


def job_for_milestones(job_id):
    return Job.objects.select_related("client", "assigned_to").get(pk=job_id)


def can_view_job_milestones(user, job):
    return user == job.client or user == job.assigned_to


def milestone_for_action(milestone_id):
    return JobMilestone.objects.select_related(
        "job",
        "job__client",
        "job__assigned_to",
    ).get(pk=milestone_id)
