"""Bookings domain services for signal-triggered side effects."""

from django.urls import reverse

from community.notifications import create_notification


def handle_appointment_created(*, appointment, created):
    """Notify creator when a new appointment record is created."""
    if not created:
        return

    client_name = appointment.client.get_full_name() or appointment.client.username
    create_notification(
        recipient=appointment.creator.user,
        title="New Appointment Booked",
        message=f"Appointment booked by {client_name} for {appointment.date} at {appointment.time}",
        link=reverse("creator_appointments"),
    )
