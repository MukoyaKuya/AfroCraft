# payments/views/__init__.py
# Re-export all view functions and decorators for backward compatibility
from payments.views.escrow import (
    fund_milestone_view,
    job_milestones_view,
    release_funds_view,
    request_release_view,
)
from payments.views.sponsorship import (
    initiate_sponsorship_view,
    promote_profile_view,
    sponsorship_callback_view,
)
from payments.views.wallet import (
    payment_history_view,
    wallet_view,
)

__all__ = [
    "fund_milestone_view",
    "initiate_sponsorship_view",
    "job_milestones_view",
    "payment_history_view",
    "promote_profile_view",
    "release_funds_view",
    "request_release_view",
    "sponsorship_callback_view",
    "wallet_view",
]
