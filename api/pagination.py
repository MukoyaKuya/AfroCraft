"""
Pagination utilities for Ujuzi.Space REST API.

All list endpoints now use Ninja's built-in ``LimitOffsetPagination`` via the
``@paginate`` decorator.  This module keeps the legacy ``paginate_queryset``
helper for any code that has not yet been migrated.
"""

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100


def normalize_pagination(limit: int = DEFAULT_PAGE_SIZE, offset: int = 0) -> tuple[int, int]:
    limit = DEFAULT_PAGE_SIZE if limit is None else limit
    offset = 0 if offset is None else offset
    limit = max(1, min(int(limit), MAX_PAGE_SIZE))
    offset = max(0, int(offset))
    return limit, offset


def paginate_queryset(queryset, *, limit: int = DEFAULT_PAGE_SIZE, offset: int = 0):
    limit, offset = normalize_pagination(limit, offset)
    return queryset[offset : offset + limit]
