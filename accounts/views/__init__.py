# accounts/views/__init__.py
# Re-export all view functions and decorators for backward compatibility
from accounts.views.auth import (
    client_login_view,
    client_register_view,
    creator_login_view,
    creator_register_view,
    logout_view,
)
from accounts.views.onboarding import creator_profile_setup_view
from accounts.views.password_reset import (
    password_reset_complete_view,
    password_reset_confirm_view,
    password_reset_done_view,
    password_reset_request_view,
)
from accounts.views.utils import _get_request_id
from accounts.views.verification import (
    resend_verification_view,
    verify_email_view,
)

__all__ = [
    "_get_request_id",
    "creator_login_view",
    "creator_profile_setup_view",
    "creator_register_view",
    "client_login_view",
    "client_register_view",
    "logout_view",
    "password_reset_complete_view",
    "password_reset_confirm_view",
    "password_reset_done_view",
    "password_reset_request_view",
    "resend_verification_view",
    "verify_email_view",
]
