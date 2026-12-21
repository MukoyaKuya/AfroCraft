"""
Signals for the community app.

Extracted from core/signals.py during domain decomposition.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver

from community import signal_services
from community.models import Answer, Notification


@receiver(post_save, sender=Answer)
def on_answer_posted(sender, instance, created, **kwargs):
    """Notify question author and check for community badges."""
    signal_services.handle_answer_posted(answer=instance, created=created)


@receiver(post_save, sender=Notification)
def on_notification_created(sender, instance, created, **kwargs):
    """Fan out every newly-created notification through one realtime path."""
    signal_services.handle_notification_created(notification=instance, created=created)
