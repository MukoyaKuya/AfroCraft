from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

from profiles.models import Agency
from users.models import User


def _get_request_id(request) -> str | None:
    """Extract request_id attached by RequestIDMiddleware."""
    return getattr(request, "request_id", None)


def agency_admin_required(view_func):
    """Decorator to ensure user is a AGENCY_ADMIN and manages a agency."""
    @login_required
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if request.user.role != User.Role.AGENCY_ADMIN:
            messages.error(request, "Access denied. Only Agency Administrators can access this portal.")
            return redirect('dashboard')

        try:
            request.agency = request.user.managed_agency
        except Agency.DoesNotExist:
            messages.error(request, "You do not have a Agency associated with your account. Please contact support.")
            return redirect('dashboard')

        return view_func(request, *args, **kwargs)
    return _wrapped_view
