from __future__ import annotations

import hashlib
from collections.abc import Callable
from functools import wraps

from django.contrib import messages
from django.core.cache import cache
from django.shortcuts import redirect


def _post_fingerprint(request, scope: str) -> str:
    session_key = getattr(getattr(request, "session", None), "session_key", "") or "no-session"
    explicit_key = request.headers.get("Idempotency-Key") or request.POST.get("idempotency_key")
    if explicit_key:
        raw = f"{scope}:explicit:{request.user.pk}:{session_key}:{explicit_key}"
    else:
        items = []
        for key in sorted(request.POST):
            if key == "csrfmiddlewaretoken":
                continue
            items.append((key, tuple(request.POST.getlist(key))))
        raw = f"{scope}:fingerprint:{request.user.pk}:{session_key}:{request.path}:{items}"
    return hashlib.sha256(raw.encode()).hexdigest()


def single_flight_post(scope: str, *, ttl: int = 30, redirect_to: Callable | None = None):
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if request.method != "POST":
                return view_func(request, *args, **kwargs)

            cache_key = f"web-single-flight:{_post_fingerprint(request, scope)}"
            if not cache.add(cache_key, "1", timeout=ttl):
                messages.info(request, "That request is already being processed. Please wait a moment.")
                if redirect_to:
                    return redirect(redirect_to(request, *args, **kwargs))
                return redirect(request.META.get("HTTP_REFERER") or "/")

            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator
