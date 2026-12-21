import logging

from channels.layers import get_channel_layer
from django.utils import timezone

from workrooms.services import ensure_workroom_for_job
from common.realtime import send_group_event
from community.emails import EmailService
from community.models import Notification
from community.notifications import push_notification
from jobs.models import JobProposal, JobRejection, JobReview, Job
from security.audit_service import AuditService
from users.models import User

logger = logging.getLogger(__name__)


def create_job(*, request, client, data):
    job = Job.objects.create(
        client=client,
        title=data["title"],
        description=data["description"],
        job_type=data["job_type"],
        skill_category=data["skill_category"],
        county=data["county"],
        budget_type=data["budget_type"] or Job.BudgetType.NEGOTIABLE,
        budget_min=data["budget_min"] if data["budget_min"] else None,
        budget_max=data["budget_max"] if data["budget_max"] else None,
        deadline=data["deadline"] if data["deadline"] else None,
        urgency=data["urgency"],
    )

    # Notify the same professionals who can see this job on the job board.
    notified_user_ids = set()
    notification_count = 0

    professionals = User.objects.filter(
        role=User.Role.CREATOR,
    ).order_by("id")

    for professional in professionals:
        try:
            notification = Notification.objects.create(
                recipient=professional,
                title="New Job Posted",
                message=f'A new job is available: "{job.title}" in {job.get_county_display()}',
                link=f"/jobs/{job.id}/",
            )
            result = push_notification(notification)
            logger.info(f"Pushed notification to user {professional.id}: {result}")
            notified_user_ids.add(professional.id)
            notification_count += 1
        except Exception:
            logger.exception(
                f"Failed to create/push notification for job_id={job.id}, user_id={professional.id}"
            )

    # Broadcast job posted event to all job board watchers (regardless of skill category)
    try:
        channel_layer = get_channel_layer()
        created_at = timezone.localtime(job.created_at).strftime("%Y-%m-%d %H:%M")
        send_group_event(
            channel_layer=channel_layer,
            group_name="jobboard",
            event={
                "type": "job.posted",
                "job_id": job.id,
                "title": job.title,
                "skill_category": job.get_skill_category_display(),
                "urgency": "Urgent" if job.urgency else "Standard",
                "created_at": created_at,
            },
            event_name="job.posted",
            object_id=job.id,
        )
    except Exception:
        logger.exception(f"Failed to broadcast job.posted event for job_id={job.id}")

    logger.info(f"Job created: id={job.id}, title={job.title}, notifications_sent={notification_count}")

    AuditService.log_resource_event(
        request=request,
        event_type="job_created",
        resource_type="Job",
        resource_id=job.id,
        details={"job_type": job.job_type, "skill_category": job.skill_category},
    )
    return job


def update_job(*, request, job, data):
    job.title = data["title"]
    job.description = data["description"]
    job.job_type = data["job_type"]
    job.skill_category = data["skill_category"]
    job.county = data["county"]
    job.budget_type = data["budget_type"]
    job.budget_min = data["budget_min"] if data["budget_min"] else None
    job.budget_max = data["budget_max"] if data["budget_max"] else None
    job.deadline = data["deadline"] if data["deadline"] else None
    job.urgency = data["urgency"]
    job.save()

    AuditService.log_resource_event(
        request=request,
        event_type="job_updated",
        resource_type="Job",
        resource_id=job.id,
        details={"job_type": job.job_type, "skill_category": job.skill_category},
    )
    return job


def cancel_job(*, request, job):
    old_status = job.status
    job.status = Job.Status.CANCELLED
    job.save()
    AuditService.log_resource_event(
        request=request,
        event_type="job_cancelled",
        resource_type="Job",
        resource_id=job.id,
        details={"previous_status": old_status, "assigned_to_id": job.assigned_to_id},
        severity="medium",
    )

    if old_status == Job.Status.OPEN:
        for proposal in job.proposals.select_related("professional"):
            Notification.objects.create(
                recipient=proposal.professional,
                message=f'Job Cancelled: The job "{job.title}" has been cancelled by the client.',
                link=f"/jobs/{job.id}/",
            )

    if old_status == Job.Status.IN_PROGRESS and job.assigned_to:
        Notification.objects.create(
            recipient=job.assigned_to,
            message=f'[Cancelled] The job "{job.title}" has been cancelled.',
            link=f"/jobs/{job.id}/",
        )

    try:
        channel_layer = get_channel_layer()
        send_group_event(
            channel_layer=channel_layer,
            group_name="jobboard",
            event={
                "type": "job.removed",
                "job_id": job.id,
                "status": job.status,
                "title": job.title,
            },
            event_name="job.removed",
            object_id=job.id,
        )
    except Exception:
        logger.exception(f"Failed to broadcast job.removed event for job_id={job.id}")


def complete_job(*, request, job):
    job.status = Job.Status.COMPLETED
    job.save()
    AuditService.log_resource_event(
        request=request,
        event_type="job_completed",
        resource_type="Job",
        resource_id=job.id,
        details={"assigned_to_id": job.assigned_to_id},
        severity="medium",
    )

    if job.assigned_to:
        Notification.objects.create(
            recipient=job.assigned_to,
            message=f'[Completed] The job "{job.title}" has been marked as completed. Your rating has increased!',
            link=f"/jobs/{job.id}/",
        )


def review_job(*, request, job, rating, comment):
    review = JobReview.objects.create(
        job=job,
        rating=rating,
        comment=comment,
    )
    AuditService.log_resource_event(
        request=request,
        event_type="job_reviewed",
        resource_type="JobReview",
        resource_id=review.id,
        details={"job_id": job.id, "assigned_to_id": job.assigned_to_id},
        severity="medium",
    )

    if job.assigned_to and hasattr(job.assigned_to, "creator_profile"):
        job.assigned_to.creator_profile.recalculate_rating()

    return review


def submit_proposal(*, request, job, professional, cover_letter, proposed_rate, rate_type, estimated_duration):
    proposal = JobProposal.objects.create(
        job=job,
        professional=professional,
        cover_letter=cover_letter,
        proposed_rate=proposed_rate,
        rate_type=rate_type or Job.BudgetType.FIXED,
        estimated_duration=estimated_duration,
    )

    Notification.objects.create(
        recipient=job.client,
        message=f'New Proposal: {professional.get_full_name()} submitted a proposal for your job "{job.title}"',
        link=f"/jobs/{job.id}/",
    )
    EmailService.send_proposal_received(proposal)
    AuditService.log_resource_event(
        request=request,
        event_type="proposal_submitted",
        resource_type="JobProposal",
        resource_id=proposal.id,
        details={"job_id": job.id},
    )
    return proposal


def accept_proposal(*, request, proposal):
    job = proposal.job
    proposal.status = JobProposal.Status.ACCEPTED
    proposal.save()

    job.status = Job.Status.IN_PROGRESS
    job.assigned_to = proposal.professional
    job.save()

    JobProposal.objects.filter(job=job).exclude(id=proposal.id).update(
        status=JobProposal.Status.REJECTED
    )
    ensure_workroom_for_job(job, request=request)
    Notification.objects.create(
        recipient=proposal.professional,
        message=f'[Accepted] Your proposal for "{job.title}" has been accepted!',
        link=f"/jobs/{job.id}/",
    )
    EmailService.send_proposal_accepted(proposal)
    AuditService.log_resource_event(
        request=request,
        event_type="proposal_accepted",
        resource_type="JobProposal",
        resource_id=proposal.id,
        details={"job_id": job.id, "professional_id": proposal.professional_id},
        severity="medium",
    )


def reject_proposal(*, request, proposal):
    job = proposal.job
    proposal.status = JobProposal.Status.REJECTED
    proposal.save()

    Notification.objects.create(
        recipient=proposal.professional,
        message=f'Proposal Update: Your proposal for "{job.title}" was not selected.',
        link=f"/jobs/{job.id}/",
    )
    EmailService.send_proposal_rejected(proposal)
    AuditService.log_resource_event(
        request=request,
        event_type="proposal_rejected",
        resource_type="JobProposal",
        resource_id=proposal.id,
        details={"job_id": job.id, "professional_id": proposal.professional_id},
        severity="medium",
    )


def shortlist_proposal(*, request, proposal):
    job = proposal.job
    proposal.status = JobProposal.Status.SHORTLISTED
    proposal.save()

    Notification.objects.create(
        recipient=proposal.professional,
        message=f'[Shortlisted] Your proposal for "{job.title}" has been shortlisted!',
        link=f"/jobs/{job.id}/",
    )
    EmailService.send_proposal_shortlisted(proposal)
    AuditService.log_resource_event(
        request=request,
        event_type="proposal_shortlisted",
        resource_type="JobProposal",
        resource_id=proposal.id,
        details={"job_id": job.id, "professional_id": proposal.professional_id},
    )


def withdraw_proposal(*, request, proposal):
    proposal.status = JobProposal.Status.WITHDRAWN
    proposal.save()
    AuditService.log_resource_event(
        request=request,
        event_type="proposal_withdrawn",
        resource_type="JobProposal",
        resource_id=proposal.id,
        details={"job_id": proposal.job_id},
        severity="medium",
    )
    Notification.objects.create(
        recipient=proposal.job.client,
        message=(
            f'Proposal Withdrawn: {proposal.professional.get_full_name()} has withdrawn '
            f'their proposal for "{proposal.job.title}".'
        ),
        link=f"/jobs/{proposal.job.id}/",
    )


def reject_job(*, request, job, professional):
    """
    Records when a Creator rejects a job from the job board.
    Creates a JobRejection record so the job doesn't show up for them again.
    """
    rejection, created = JobRejection.objects.get_or_create(
        job=job,
        professional=professional,
    )
    
    AuditService.log_resource_event(
        request=request,
        event_type="job_rejected",
        resource_type="JobRejection",
        resource_id=rejection.id,
        details={"job_id": job.id, "professional_id": professional.id},
    )
    
    return rejection
