"""
Signals for the jobs app.

Extracted from core/signals.py during domain decomposition.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver

from jobs import signal_services
from jobs.models import JobProposal


@receiver(post_save, sender=JobProposal)
def notify_client_on_proposal(sender, instance, created, **kwargs):
    """Notify client when a new proposal is submitted."""
    signal_services.handle_job_proposal_created(proposal=instance, created=created)
