from django.urls import path

from accounts.views.auth import (
    creator_login_view,
    creator_register_view,
    client_login_view,
    client_register_view,
    logout_view,
)
from accounts.views.onboarding import creator_profile_setup_view
from accounts.views.password_reset import (
    password_reset_complete_view,
    password_reset_confirm_view,
    password_reset_done_view,
    password_reset_request_view,
)
from accounts.views.verification import resend_verification_view, verify_email_view

urlpatterns = [
    # ── Registration ───────────────────────────────────────
    path("client/register/", client_register_view, name="client_register"),
    path("creator/register/", creator_register_view, name="creator_register"),

    # ── Login ──────────────────────────────────────────────
    path("client/login/", client_login_view, name="client_login"),
    path("creator/login/", creator_login_view, name="creator_login"),

    # ── Profile Setup ──────────────────────────────────────
    path("creator/profile-setup/", creator_profile_setup_view, name="creator_profile_setup"),

    # ── Verification ───────────────────────────────────────
    path("verify-email/<str:token>/", verify_email_view, name="verify_email"),
    path("resend-verification/", resend_verification_view, name="resend_verification"),

    # ── Logout ─────────────────────────────────────────────
    path("logout/", logout_view, name="logout"),

    # ── Password Reset ─────────────────────────────────────
    path("password-reset/", password_reset_request_view, name="password_reset"),
    path("password-reset/done/", password_reset_done_view, name="password_reset_done"),
    path("password-reset/confirm/<uidb64>/<token>/", password_reset_confirm_view, name="password_reset_confirm"),
    path("password-reset/complete/", password_reset_complete_view, name="password_reset_complete"),
]
