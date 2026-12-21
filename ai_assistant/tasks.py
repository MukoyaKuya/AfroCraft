"""
Celery tasks for async AI chat response generation.

Dispatched by chat_api_view so the HTTP request returns immediately
while the AI provider call runs in a background worker.
"""
import json
import logging

from celery import shared_task

from ai_assistant.models import AIChatMessage, AIChatSession
from ai_assistant.recommendations import build_creator_recommendations, infer_skill_category_from_text
from ai_assistant.services import AIService
from common.logging_utils import get_safe_logger

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    max_retries=2,
    default_retry_delay=30,  # seconds between retries
    acks_late=True,
)
def generate_ai_response(self, session_id: str, user_message: str):
    """
    Generate an AI response for a chat session asynchronously.

    The task:
    1. Loads the session + message history
    2. Calls the AI service (Gemini / Groq fallback)
    3. Saves the AI response to the session
    4. Updates session status to COMPLETE or ERROR

    The caller (chat_api_view) has already created the session and saved the
    user message.  This task picks up from there.
    """
    safe_logger = get_safe_logger(__name__)

    try:
        session = AIChatSession.objects.get(session_id=session_id)
    except AIChatSession.DoesNotExist:
        safe_logger.error("generate_ai_response called for non-existent session %s", session_id)
        return {"error": "Session not found"}

    # Build history from previous messages
    recent_messages = list(session.messages.order_by("-created_at")[:10])
    recent_messages.reverse()
    history = []
    for msg in recent_messages:
        role = "user" if msg.role == AIChatMessage.Role.USER else "model"
        history.append({"role": role, "parts": [msg.content]})

    try:
        # Call AI service
        ai_service = AIService()
        ai_response = ai_service.get_response(history, user_message)

        # Security: validate response
        from ai_assistant.security import validate_ai_response
        ai_response = validate_ai_response(ai_response, user_message)

        ai_text = ai_response.get("message", "I'm sorry, I couldn't process that.")
        category = ai_response.get("category")

        # Save AI message
        AIChatMessage.objects.create(
            session=session,
            role=AIChatMessage.Role.AI,
            content=ai_text,
        )

        # Recommendations logic
        recommendation_category = infer_skill_category_from_text(user_message, ai_text, category)
        if recommendation_category:
            session.suggested_category = recommendation_category

        # Store response metadata on the session for the polling endpoint to return
        # We use a JSON-encoded field approach — store in a session attribute.
        session._response_data = {
            "response": ai_text,
            "category": recommendation_category or category,
            "category_label": None,  # resolved at read time
            "recommendation_note": None,
            "recommendations": None,
        }

        # Resolve recommendations (we compute them now so the polling endpoint
        # can return them instantly)
        recommendations, category_label, recommendation_note = build_creator_recommendations(
            recommendation_category,
        )
        session._response_data["category_label"] = category_label
        session._response_data["recommendation_note"] = recommendation_note
        session._response_data["recommendations"] = recommendations

        # Persist response data as JSON in summary field (convenient existing field),
        # mark session complete
        session.summary = json.dumps(session._response_data)
        session.status = AIChatSession.Status.COMPLETE
        session.save(update_fields=["status", "summary", "suggested_category"])

        safe_logger.info(
            "AI response generated for session %s (category=%s)",
            str(session.session_id)[:8],
            recommendation_category or category,
        )

    except Exception as exc:
        safe_logger.error(
            "AI response failed for session %s: %s",
            str(session_id)[:8],
            exc,
            exc_info=True,
        )

        # Attempt retry before marking ERROR — the frontend polls and would
        # show an error prematurely if we set ERROR now.
        try:
            raise self.retry(exc=exc)
        except Exception:
            pass  # max_retries exhausted — final failure below

        session.status = AIChatSession.Status.ERROR
        session.error_message = str(exc)[:500]
        session.save(update_fields=["status", "error_message"])
