from django.urls import path

from bookings.views_appointments import (
    appointment_detail_view,
    book_appointment_view,
    checkout_view,
    client_appointments_view,
    creator_accept_appointment_view,
    creator_cancel_appointment_view,
    creator_delete_appointment_view,
    delete_appointment_view,
    reschedule_appointment_view,
    submit_review_view,
    video_call_view,
)
from bookings.views_availability import (
    api_available_slots,
    calendar_view,
    delete_availability_slot_view,
    manage_availability_view,
)
from bookings.views_calendar_export import creator_ical_feed
from bookings.views_creator import creator_appointments_view, mark_appointment_complete_view
from bookings.views_payments import (
    creator_earnings_view,
    payment_callback_view,
    request_payout_view,
    simulate_callback_view,
)

urlpatterns = [
    path("creators/<int:creator_id>/book/", book_appointment_view, name="book_creator"),
    path("appointments/<int:appointment_id>/checkout/", checkout_view, name="checkout"),
    path("appointments/client/", client_appointments_view, name="client_appointments"),
    path("appointments/<int:appointment_id>/delete/", delete_appointment_view, name="delete_appointment"),
    path(
        "appointments/<int:appointment_id>/delete-creator/",
        creator_delete_appointment_view,
        name="creator_delete_appointment",
    ),
    path(
        "appointments/<int:appointment_id>/cancel-creator/",
        creator_cancel_appointment_view,
        name="creator_cancel_appointment",
    ),
    path(
        "appointments/<int:appointment_id>/accept-creator/",
        creator_accept_appointment_view,
        name="creator_accept_appointment",
    ),
    path(
        "appointments/<int:appointment_id>/reschedule/",
        reschedule_appointment_view,
        name="reschedule_appointment",
    ),
    path("appointments/<int:appointment_id>/detail/", appointment_detail_view, name="appointment_detail"),
    path("appointments/<int:appointment_id>/review/", submit_review_view, name="submit_review"),
    path("appointments/creator/", creator_appointments_view, name="creator_appointments"),
    path(
        "appointments/<int:appointment_id>/complete/",
        mark_appointment_complete_view,
        name="mark_appointment_complete",
    ),
    path("appointments/<int:appointment_id>/join/", video_call_view, name="video_call"),
    path("webhooks/mpesa/appointment/", payment_callback_view, name="payment_callback"),
    path("dev/simulate-callback/", simulate_callback_view, name="simulate_callback"),
    path("appointments/calendar/", calendar_view, name="calendar"),
    path("creator/availability/", manage_availability_view, name="manage_availability"),
    path("web/creators/slots/", api_available_slots, name="creator_api_available_slots"),
    path(
        "web/creators/slots/<int:slot_id>/delete/",
        delete_availability_slot_view,
        name="creator_api_delete_slot",
    ),
    path("calendar/export.ics", creator_ical_feed, name="creator_ical_feed"),
    path("creator/earnings/", creator_earnings_view, name="creator_earnings"),
    path("creator/payout/request/", request_payout_view, name="request_payout"),
]
