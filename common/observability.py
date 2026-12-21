"""Small cache-backed counters for operational visibility.

These counters are intentionally lightweight: they make local readiness tests and
logs more informative without introducing a metrics vendor dependency.
"""

import logging

from django.core.cache import cache

logger = logging.getLogger(__name__)

COUNTER_PREFIX = "ops-counter"
DEFAULT_COUNTER_TIMEOUT = 60 * 60 * 24


def counter_key(name, tags=None):
    tag_items = sorted((tags or {}).items())
    tag_suffix = "".join(f":{key}={value}" for key, value in tag_items)
    return f"{COUNTER_PREFIX}:{name}{tag_suffix}"


def increment_counter(name, *, tags=None, amount=1, timeout=DEFAULT_COUNTER_TIMEOUT):
    key = counter_key(name, tags)
    try:
        return cache.incr(key, amount)
    except ValueError:
        cache.set(key, amount, timeout=timeout)
        return amount
    except Exception:
        logger.debug("Unable to increment observability counter %s", key, exc_info=True)
        return None
