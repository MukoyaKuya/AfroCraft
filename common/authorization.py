"""
Authorization helpers for Ujuzi.Space.
"""
import logging
from functools import wraps

from django.contrib import messages
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect

logger = logging.getLogger(__name__)


def require_object_ownership(model, lookup_field='pk', owner_field='user',
                             param_name='pk', redirect_url='home'):
    """
    Decorator to ensure user owns the object they are accessing.
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            object_id = kwargs.get(param_name)

            if not object_id:
                logger.warning(f"Authorization check failed: No {param_name} in URL")
                messages.error(request, "Invalid request.")
                return redirect(redirect_url)

            obj = get_object_or_404(model, **{lookup_field: object_id})
            owner = getattr(obj, owner_field, None)

            if owner != request.user:
                logger.warning(
                    f"Authorization denied: User {request.user.username} "
                    f"attempted to access {model.__name__} {object_id} "
                    f"owned by {owner}"
                )
                messages.error(request, "You don't have permission to access this resource.")
                return HttpResponseForbidden("Permission denied")

            return view_func(request, *args, **kwargs)

        return wrapped
    return decorator


def require_role(allowed_roles):
    """
    Decorator to restrict view access to specific user roles.
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                messages.error(request, "Please login to continue.")
                return redirect('client_login')

            user_role = request.user.role

            if user_role not in allowed_roles:
                logger.warning(
                    f"Role authorization denied: User {request.user.username} "
                    f"with role {user_role} attempted to access {view_func.__name__} "
                    f"(requires: {allowed_roles})"
                )
                messages.error(request, f"This page is only accessible to {', '.join(allowed_roles).lower()}s.")
                return redirect('home')

            return view_func(request, *args, **kwargs)

        return wrapped
    return decorator


def check_object_permission(user, obj, owner_field='user'):
    """
    Check if user has permission to access an object.
    """
    if not user.is_authenticated:
        return False

    if user.is_superuser:
        return True

    owner = getattr(obj, owner_field, None)
    return owner == user
