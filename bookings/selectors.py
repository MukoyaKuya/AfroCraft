from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone

from bookings.models import Appointment, AvailabilitySlot
from payments.models import Payment, Payout
from profiles.models import CreatorProfile


def payment_history_for_client(user):
    return Payment.objects.filter(
        appointment__client=user
    ).select_related(
        "appointment",
        "appointment__creator",
        "appointment__creator__user",
    ).order_by("-created_at")


def get_creator_profile_or_404(creator_id):
    return get_object_or_404(CreatorProfile, pk=creator_id)


def get_checkout_appointment_or_404(appointment_id, client):
    return get_object_or_404(
        Appointment.objects.select_related("creator", "creator__user"),
        id=appointment_id,
        client=client,
    )


def client_appointments_for_user(user, status_filter=None):
    appointments = user.client_appointments.select_related(
        "creator",
        "creator__user",
        "review",
    ).order_by("-date", "-time")
    if status_filter:
        appointments = appointments.filter(status=status_filter)
    return appointments


def get_client_appointment_or_404(appointment_id, client, *, include_review=False):
    related = ["creator", "creator__user", "slot"]
    if include_review:
        related = ["client", "creator", "creator__user", "review"]
    return get_object_or_404(
        Appointment.objects.select_related(*related),
        id=appointment_id,
        client=client,
    )


def get_creator_appointment_or_404(appointment_id, user):
    return get_object_or_404(
        Appointment.objects.select_related("client", "creator", "creator__user", "slot"),
        id=appointment_id,
        creator__user=user,
    )


def get_participant_appointment_or_404(appointment_id, user):
    return get_object_or_404(
        Appointment.objects.select_related(
            "client",
            "creator",
            "creator__user",
            "payment",
            "review",
        ).filter(Q(client=user) | Q(creator__user=user)),
        id=appointment_id,
    )


def recent_completed_payments_for_creator(profile, *, limit=10):
    return Payment.objects.filter(
        appointment__creator=profile,
        status=Payment.Status.COMPLETED,
    ).order_by("-created_at")[:limit]


def recent_payouts_for_creator(profile, *, limit=10):
    return Payout.objects.filter(creator=profile).order_by("-created_at")[:limit]


def calendar_appointments_for_user(user):
    if user.is_creator:
        try:
            return user.creator_profile.creator_appointments.select_related("client")
        except CreatorProfile.DoesNotExist:
            return []
    return user.client_appointments.select_related("creator", "creator__user")


def future_availability_slots(profile):
    return AvailabilitySlot.objects.filter(
        creator=profile,
        date__gte=timezone.localdate(),
    )


def get_availability_slot_or_404(slot_id):
    return get_object_or_404(AvailabilitySlot, id=slot_id)
