"""
Compatibility facade for booking views.

The implementation lives in focused modules so booking, creator workflow,
payment callback, availability, and calendar-export behavior can evolve without
turning this module back into a large mixed-responsibility view file.
"""

from bookings.views_creator import creator_appointments_view, mark_appointment_complete_view
from bookings.views_appointments import (
    creator_accept_appointment_view,
    creator_cancel_appointment_view,
    creator_delete_appointment_view,
    appointment_detail_view,
    book_appointment_view,
    checkout_view,
    client_appointments_view,
    delete_appointment_view,
    payment_history_view,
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
from bookings.views_payments import (
    _verify_mpesa_callback,
    creator_earnings_view,
    payment_callback_view,
    request_payout_view,
    simulate_callback_view,
)

__all__ = [
    "_verify_mpesa_callback",
    "creator_accept_appointment_view",
    "creator_appointments_view",
    "creator_cancel_appointment_view",
    "creator_delete_appointment_view",
    "creator_earnings_view",
    "creator_ical_feed",
    "api_available_slots",
    "appointment_detail_view",
    "book_appointment_view",
    "calendar_view",
    "checkout_view",
    "client_appointments_view",
    "delete_appointment_view",
    "delete_availability_slot_view",
    "manage_availability_view",
    "mark_appointment_complete_view",
    "payment_callback_view",
    "payment_history_view",
    "request_payout_view",
    "reschedule_appointment_view",
    "simulate_callback_view",
    "submit_review_view",
    "video_call_view",
]


for _name in __all__:
    globals()[_name].__module__ = __name__

del _name
