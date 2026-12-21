from __future__ import annotations

import hashlib
from collections.abc import Callable
from functools import wraps
from typing import Any

from django.core.cache import cache

from api.errors import APIHttpError, ErrorCode

_MISSING = object()


def _idempotency_cache_key(request, scope: str) -> str | None:
    raw_key = request.headers.get("Idempotency-Key")
    if not raw_key:
        return None

    user_id = getattr(getattr(request, "auth", None), "pk", "anonymous")
    digest = hashlib.sha256(f"{scope}:{user_id}:{raw_key}".encode()).hexdigest()
    return f"api-idempotency:{digest}"


def idempotent_api_action(scope: str, *, ttl: int = 60 * 60 * 24, lock_ttl: int = 60):
    def decorator(view_func: Callable[..., Any]):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            cache_key = _idempotency_cache_key(request, scope)
            if not cache_key:
                return view_func(request, *args, **kwargs)

            response_key = f"{cache_key}:response"
            cached_response = cache.get(response_key, _MISSING)
            if cached_response is not _MISSING:
                return cached_response

            lock_key = f"{cache_key}:lock"
            if not cache.add(lock_key, "1", timeout=lock_ttl):
                cached_response = cache.get(response_key, _MISSING)
                if cached_response is not _MISSING:
                    return cached_response
                raise APIHttpError(
                    409,
                    "A request with this Idempotency-Key is already being processed.",
                    error_code=ErrorCode.CONFLICT_DUPLICATE_REQUEST,
                )

            try:
                response = view_func(request, *args, **kwargs)
                cache.set(response_key, response, timeout=ttl)
                return response
            except Exception:
                cache.delete(response_key)
                raise
            finally:
                cache.delete(lock_key)

        return wrapper

    return decorator
