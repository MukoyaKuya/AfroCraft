import uuid

from django.conf import settings
from django.shortcuts import get_object_or_404
from ninja import Router

from ai_assistant.models import AIChatMessage, AIChatSession
from api.audit import AI_CHAT_SENT, AI_SESSION_CREATED, audit
from api.auth import JWTAuth
from api.ratelimit import api_rate_limit
from api.schemas import AIChatDispatchOutput, AIChatInput, AIChatStatusOutput

router = Router(auth=JWTAuth())


@router.post("/chat/", response=AIChatDispatchOutput)
@api_rate_limit(key="user", rate="30/m")
def chat_with_ai(request, payload: AIChatInput):
    """Chat with the Ujuzi.Space AI project assistant.

    **Async flow:** dispatches a Celery task and returns immediately with
    ``session_id`` and ``status: \"PROCESSING\"``.  The client polls
    ``GET /api/ai/chat/{session_id}/status/`` until status becomes
    ``COMPLETE``.

    During load-testing (``LOAD_TEST_AI_MOCK = True``) the response is
    generated synchronously so tests and load scripts don't need a running
    Celery worker.
    """
    from django.core.exceptions import ValidationError as DjangoValidationError

    from ai_assistant.security import sanitize_ai_input
    from ai_assistant.services import AIService, dispatch_ai_response
    from api.errors import APIHttpError, ErrorCode

    user = request.auth

    try:
        safe_message = sanitize_ai_input(payload.message)
    except DjangoValidationError as exc:
        message = "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
        raise APIHttpError(400, message, error_code=ErrorCode.VALIDATION_ERROR) from exc

    # Resolve or create chat session
    if payload.session_id:
        session = get_object_or_404(AIChatSession, session_id=payload.session_id, user=user)
    else:
        session = AIChatSession.objects.create(
            user=user,
            session_id=str(uuid.uuid4()),
        )

    # Save user message
    AIChatMessage.objects.create(
        session=session,
        content=safe_message,
        role=AIChatMessage.Role.USER,
    )

    # Audit log
    event = AI_SESSION_CREATED if payload.session_id is None else AI_CHAT_SENT
    audit(request, event, "AIChatSession", str(session.session_id),
          details={"msg_len": len(safe_message)})

    # ── Synchronous path (load-test / mock) ──
    if getattr(settings, "LOAD_TEST_AI_MOCK", False):
        # Retrieve history for context
        messages = AIChatMessage.objects.filter(session=session).order_by("created_at")
        history = []
        for msg in messages:
            history.append({
                "role": "user" if msg.role == AIChatMessage.Role.USER else "model",
                "parts": [msg.content],
            })

        ai_service = AIService()
        ai_response = ai_service.get_response(history, safe_message)

        ai_message_text = ai_response.get("message", "")
        category = ai_response.get("category")
        is_in_scope = ai_response.get("is_in_scope", True)

        # Save assistant message
        AIChatMessage.objects.create(
            session=session,
            content=ai_message_text,
            role=AIChatMessage.Role.AI,
        )

        if category:
            session.suggested_category = category
            session.save(update_fields=["suggested_category"])

        return AIChatDispatchOutput(
            session_id=str(session.session_id),
            status=AIChatSession.Status.COMPLETE,
            message=ai_message_text,
            category=category,
            is_in_scope=is_in_scope,
        )

    # ── Production path: dispatch Celery task ──
    if not dispatch_ai_response(session=session, user_message=safe_message):
        raise APIHttpError(
            503,
            "The AI assistant is temporarily unavailable. Please try again.",
            error_code=ErrorCode.SERVICE_UNAVAILABLE,
        )

    return AIChatDispatchOutput(
        session_id=str(session.session_id),
        status=AIChatSession.Status.PROCESSING,
    )


@router.get("/chat/{session_id}/status/", response=AIChatStatusOutput)
@api_rate_limit(key="user", rate="60/m")
def chat_status(request, session_id: str):
    """Polling endpoint — returns the current status of an AI chat response.

    * ``WAITING`` / ``PROCESSING`` — still in progress, keep polling.
    * ``COMPLETE`` — response is ready; ``message``, ``category``, and
      ``is_in_scope`` are populated.
    * ``ERROR`` — something went wrong; check the ``message`` field.
    """
    user = request.auth
    session = get_object_or_404(AIChatSession, session_id=session_id, user=user)

    if session.status in (AIChatSession.Status.WAITING, AIChatSession.Status.PROCESSING):
        return AIChatStatusOutput(status=session.status)

    if session.status == AIChatSession.Status.ERROR:
        return AIChatStatusOutput(
            status=AIChatSession.Status.ERROR,
            message=session.error_message or "The AI assistant encountered an error. Please try again.",
        )

    # COMPLETE — parse response data from session.summary (JSON stored by Celery task)
    import json
    try:
        response_data = json.loads(session.summary) if session.summary else {}
    except (json.JSONDecodeError, TypeError):
        response_data = {}

    # Fallback: if summary field is empty (pre-async sessions), retrieve the last AI message
    ai_message = response_data.get("response", "")
    if not ai_message:
        last_ai = session.messages.filter(role=AIChatMessage.Role.AI).order_by("-created_at").first()
        ai_message = last_ai.content if last_ai else ""

    return AIChatStatusOutput(
        status=AIChatSession.Status.COMPLETE,
        session_id=str(session.session_id),
        message=ai_message,
        category=response_data.get("category"),
    )
