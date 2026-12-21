from functools import wraps

from allauth.account.decorators import reauthentication_required
from allauth.mfa.utils import is_mfa_enabled
from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect


def _setting_enabled(name, default):
    return bool(getattr(settings, name, default))


def sensitive_action_required(function=None):
    """
    Require MFA enrollment and recent reauthentication for sensitive actions.

    The production defaults are strict, while development and tests can opt in
    with override_settings without breaking existing force_login based tests.
    """

    def decorator(view_func):
        reauthenticated_view = reauthentication_required(
            view_func,
            enabled=lambda request: _setting_enabled(
                "SENSITIVE_ACTION_REAUTH_REQUIRED",
                not settings.DEBUG,
            ),
        )

        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if _setting_enabled("SENSITIVE_ACTION_MFA_REQUIRED", not settings.DEBUG) and not is_mfa_enabled(
                request.user
            ):
                messages.error(
                    request,
                    "Set up two-factor authentication before continuing with this sensitive action.",
                )
                return redirect("mfa_index")

            return reauthenticated_view(request, *args, **kwargs)

        return _wrapped_view

    if function:
        return decorator(function)
    return decorator
