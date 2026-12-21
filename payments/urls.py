from django.urls import path

from payments.views.asset_purchases import asset_purchase_callback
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
from payments.views.wallet import payment_history_view, wallet_view

urlpatterns = [
    path("payments/history/", payment_history_view, name="payment_history"),
    path("jobs/<int:job_id>/milestones/", job_milestones_view, name="job_milestones"),
    path("milestones/<int:milestone_id>/fund/", fund_milestone_view, name="fund_milestone"),
    path("milestones/<int:milestone_id>/request-release/", request_release_view, name="request_release"),
    path("milestones/<int:milestone_id>/release/", release_funds_view, name="release_funds"),
    path("dashboard/wallet/", wallet_view, name="wallet"),
    # Sponsorship / Profile Promotion
    path("creator/promote/", promote_profile_view, name="promote_profile"),
    path("creator/promote/pay/", initiate_sponsorship_view, name="initiate_sponsorship"),
    path("webhooks/mpesa/sponsorship/", sponsorship_callback_view, name="sponsorship_callback"),
    path("webhooks/mpesa/asset-purchase/", asset_purchase_callback, name="asset_purchase_callback"),
]
