def _get_request_id(request) -> str | None:
    """Extract request_id attached by RequestIDMiddleware."""
    return getattr(request, "request_id", None)
