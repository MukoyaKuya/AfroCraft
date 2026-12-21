"""
Signals for the bookings app.

Extracted from core/signals.py during domain decomposition.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver

from bookings.models import Appointment
from bookings.services import signal_handlers


@receiver(post_save, sender=Appointment)
def notify_creator_on_booking(sender, instance, created, **kwargs):
    """Notify creator when an appointment is booked."""
    signal_handlers.handle_appointment_created(appointment=instance, created=created)
