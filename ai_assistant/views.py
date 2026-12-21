import json

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods

from ai_assistant.models import AIChatMessage, AIChatSession
from ai_assistant.recommendations import (
    build_creator_recommendations,
    infer_skill_category_from_text,
)


@ensure_csrf_cookie
def chat_view(request):
    """
    Render the AI Chat Interface.
    """
    session_id = request.GET.get('session_id')

    context = {
        'page_title': 'AI Project & Creative Assistant | Ujuzi.Space',
        'session_id': session_id
    }
    return render(request, 'ai/chat.html', context)


@require_http_methods(["POST"])
def chat_api_view(request):
    """
    Handle chat messages via AJAX.

    **Async flow:**
    1. Validate input, create/load session, save user message
    2. Dispatch Celery task ``generate_ai_response``
    3. Return immediately with ``session_id`` and ``status: "PROCESSING"``
    4. Frontend polls ``chat_status_view`` until ``status == "COMPLETE"``

    During load-testing (LOAD_TEST_AI_MOCK = True) the response is generated
    synchronously so tests and load scripts don't need a running Celery worker.
    """
    from django.core.exceptions import ValidationError as DjangoValidationError

    from ai_assistant.security import sanitize_ai_input
    from common.logging_utils import get_safe_logger

    logger = get_safe_logger(__name__)

    try:
        data = json.loads(request.body)
        user_message = data.get('message', '').strip()
        session_id = data.get('session_id')

        if not user_message:
            return JsonResponse({'error': 'Message is required'}, status=400)

        # GUEST LIMIT CHECK
        if not request.user.is_authenticated:
            guest_count = request.session.get('ai_chat_count', 0)
            if guest_count >= 2:
                return JsonResponse({
                    'limit_reached': True,
                    'error': 'You have reached the guest limit of 2 questions. Please sign in to continue.'
                }, status=200)

        # SECURITY: Enhanced input sanitization and prompt injection detection
        try:
            user_message = sanitize_ai_input(user_message)
        except DjangoValidationError as e:
            logger.safe_warning("Blocked potential prompt injection: {ip}", ip=request.META.get('REMOTE_ADDR'))
            return JsonResponse({
                'error': str(e),
                'blocked': True
            }, status=400)

        # --- Resolve or create session ---
        session = None
        if session_id:
            session_id = str(session_id)
            session_qs = AIChatSession.objects
            if request.user.is_authenticated:
                session_qs = session_qs.filter(user=request.user)
            else:
                guest_session_ids = request.session.get('ai_chat_session_ids', [])
                session_qs = session_qs.filter(user__isnull=True) if session_id in guest_session_ids else session_qs.none()
            try:
                session = session_qs.get(session_id=session_id)
            except (AIChatSession.DoesNotExist, ValueError, DjangoValidationError):
                session = None

        if session is None:
            session = AIChatSession.objects.create(
                user=request.user if request.user.is_authenticated else None
            )
            if not request.user.is_authenticated:
                guest_session_ids = request.session.get('ai_chat_session_ids', [])
                guest_session_ids.append(str(session.session_id))
                request.session['ai_chat_session_ids'] = guest_session_ids[-10:]

        # Save User Message
        AIChatMessage.objects.create(
            session=session,
            role=AIChatMessage.Role.USER,
            content=user_message
        )

        # --- Dispatch AI response generation ---
        if getattr(settings, 'LOAD_TEST_AI_MOCK', False):
            # Synchronous path for testing/load tests
            from ai_assistant.security import validate_ai_response
            from ai_assistant.services import AIService

            ai_service = AIService()

            # Build history
            recent_messages = list(session.messages.order_by('-created_at')[:10])
            recent_messages.reverse()
            history = []
            for msg in recent_messages:
                role = 'user' if msg.role == AIChatMessage.Role.USER else 'model'
                history.append({'role': role, 'parts': [msg.content]})

            ai_response = ai_service.get_response(history, user_message)
            ai_response = validate_ai_response(ai_response, user_message)

            ai_text = ai_response.get('message', "I'm sorry, I couldn't process that.")
            category = ai_response.get('category')

            AIChatMessage.objects.create(
                session=session,
                role=AIChatMessage.Role.AI,
                content=ai_text
            )

            recommendation_category = infer_skill_category_from_text(user_message, ai_text, category)
            recommendations, category_label, recommendation_note = build_creator_recommendations(recommendation_category)
            if recommendation_category:
                session.suggested_category = recommendation_category

            # Store result data in summary field (same format as Celery path)
            session.summary = json.dumps({
                "response": ai_text,
                "category": recommendation_category or category,
                "category_label": category_label,
                "recommendation_note": recommendation_note,
                "recommendations": recommendations,
            })
            session.status = AIChatSession.Status.COMPLETE
            session.save(update_fields=['status', 'summary', 'suggested_category'])

            if not request.user.is_authenticated:
                request.session['ai_chat_count'] = request.session.get('ai_chat_count', 0) + 1
                request.session.modified = True

            return JsonResponse({
                'response': ai_text,
                'session_id': str(session.session_id),
                'status': AIChatSession.Status.COMPLETE,
                'category': recommendation_category or category,
                'category_label': category_label,
                'recommendation_note': recommendation_note,
                'recommendations': recommendations
            })

        # ── Dispatch AI response generation task ──
        from ai_assistant.services import dispatch_ai_response

        if not dispatch_ai_response(session=session, user_message=user_message):
            return JsonResponse(
                {
                    'session_id': str(session.session_id),
                    'status': AIChatSession.Status.ERROR,
                    'error': session.error_message,
                },
                status=503,
            )

        if not request.user.is_authenticated:
            request.session['ai_chat_count'] = request.session.get('ai_chat_count', 0) + 1
            request.session.modified = True

        session.refresh_from_db()
        if session.status == AIChatSession.Status.COMPLETE:
            response_data = {}
            if session.summary:
                try:
                    response_data = json.loads(session.summary)
                except Exception:
                    response_data = {}
            return JsonResponse({
                'session_id': str(session.session_id),
                'status': AIChatSession.Status.COMPLETE,
                'response': response_data.get('response', ''),
                'category': response_data.get('category'),
                'category_label': response_data.get('category_label'),
                'recommendation_note': response_data.get('recommendation_note'),
                'recommendations': response_data.get('recommendations', []),
            })

        return JsonResponse({
            'session_id': str(session.session_id),
            'status': session.status,
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({'error': str(e)}, status=500)


@require_http_methods(["GET"])
def chat_status_view(request, session_id):
    """
    Polling endpoint that returns the current status of an AI response.

    Once the Celery task completes, the response payload (message, category,
    recommendations) is included so the frontend can render everything in one go.
    """
    session = get_object_or_404(AIChatSession, session_id=session_id)

    if session.status == AIChatSession.Status.WAITING:
        return JsonResponse({'status': 'PENDING'})

    if session.status == AIChatSession.Status.PROCESSING:
        return JsonResponse({'status': 'PROCESSING'})

    if session.status == AIChatSession.Status.ERROR:
        return JsonResponse({
            'status': 'ERROR',
            'error': session.error_message or 'The AI assistant encountered an error. Please try again.',
        })

    # ── COMPLETE ──
    # The Celery task stores result data as JSON in session.summary
    try:
        response_data = json.loads(session.summary) if session.summary else {}
    except (json.JSONDecodeError, TypeError):
        response_data = {}

    return JsonResponse({
        'status': AIChatSession.Status.COMPLETE,
        'session_id': str(session.session_id),
        'response': response_data.get('response', ''),
        'category': response_data.get('category'),
        'category_label': response_data.get('category_label'),
        'recommendation_note': response_data.get('recommendation_note'),
        'recommendations': response_data.get('recommendations', []),
    })
