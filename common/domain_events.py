"""Tiny in-process domain event dispatcher for modular-monolith side effects."""

import logging
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

from django.db import transaction
from django.utils import timezone

from common.observability import increment_counter

logger = logging.getLogger(__name__)

Handler = Callable[["DomainEvent"], None]
_handlers: dict[str, list[Handler]] = defaultdict(list)


@dataclass(frozen=True)
class DomainEvent:
    type: str
    payload: dict
    source: str = ""
    occurred_at: datetime = field(default_factory=timezone.now)


def register(event_type):
    def decorator(handler):
        _handlers[event_type].append(handler)
        return handler

    return decorator


def publish(event, *, on_commit=False):
    def deliver():
        handlers = list(_handlers.get(event.type, ()))
        if not handlers:
            increment_counter("domain_event.unhandled", tags={"event": event.type})
            logger.info("No handlers registered for domain event %s", event.type)
            return

        for handler in handlers:
            try:
                handler(event)
                increment_counter("domain_event.handled", tags={"event": event.type})
            except Exception:
                increment_counter("domain_event.failed", tags={"event": event.type})
                logger.exception("Domain event handler failed event=%s handler=%s", event.type, handler)
                raise

    if on_commit:
        transaction.on_commit(deliver)
        return

    deliver()
