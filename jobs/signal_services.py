"""Jobs domain services for signal-triggered side effects."""

from django.urls import reverse

from community.models import Notification


def handle_job_proposal_created(*, proposal, created):
    """Notify client when a new proposal is submitted."""
    if not created:
        return

    job = proposal.job
    Notification.objects.create(
        recipient=job.client,
        title="New Proposal",
        message=f"You received a proposal for '{job.title}'",
        link=reverse("job_detail", args=[job.pk]),
    )
