import logging

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import F
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django_ratelimit.decorators import ratelimit

from community.models import Answer, Question
from community.selectors import (
    online_user_count,
    paginated_feed_items,
    parse_question_ids,
    personalized_hub_post_queryset,
    question_detail_queryset,
    question_like_count_queryset,
    questions_list_queryset,
    related_questions_for,
    skillhub_feed_queryset,
    top_contributors,
    trending_skill_categories,
)
from community.services import (
    accept_answer,
    add_answer_to_question,
    create_question_post,
    repost_question,
    toggle_answer_vote,
    toggle_question_vote,
    toggle_saved_question,
    validate_question_image,
)
from community.skillhub_feed import (
    push_hub_post_comment_updated,
    push_hub_post_created,
    push_hub_post_like_updated,
)
from content.models import Advertisement
from profiles.models import CreatorProfile

logger = logging.getLogger(__name__)

@ratelimit(key='ip', rate='30/m', block=True)
def questions_list_view(request):
    """
    Public Q&A forum with robust search, filter, and sort capabilities.
    """
    sort_by = request.GET.get('sort', 'newest')
    category = request.GET.get('category')
    query = request.GET.get('q')
    page_obj = Paginator(questions_list_queryset(request.GET, request.user), 10).get_page(request.GET.get('page'))

    context = {
        'questions': page_obj,
        'skill_categories': CreatorProfile.Skill.choices,
        'current_sort': sort_by,
        'current_category': category,
        'query': query,
        'breadcrumbs': [
            {'name': 'Home', 'url': '/', 'icon': True},
            {'name': 'SkillHub Q&A', 'url': None},
        ],
    }
    return render(request, 'questions/list.html', context)


def question_detail_view(request, pk):
    """Question detail with answers."""
    question = get_object_or_404(question_detail_queryset(), pk=pk)

    # Increment view count (Unique per session)
    session_key = f'viewed_question_{question.pk}'
    if not request.session.get(session_key, False):
        Question.objects.filter(pk=question.pk).update(views=F('views') + 1)
        # Reload to get new value for template
        question.refresh_from_db()
        request.session[session_key] = True

    # Handle answer submission
    if request.method == 'POST' and request.user.is_authenticated:
        content = request.POST.get('content', '').strip()
        if content:
            answer, parent, comment_count = add_answer_to_question(
                question=question,
                user=request.user,
                content=content,
                parent_id=request.POST.get('parent_id'),
                on_comment_count_updated=push_hub_post_comment_updated,
            )

            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': True,
                    'answer_id': answer.pk,
                    'parent_id': parent.pk if parent else None,
                    'comment_count': comment_count,
                })
            return redirect('question_detail', pk=pk)

    # Get related questions (same skill category)
    related_questions = related_questions_for(question)

    context = {
        'question': question,
        'related_questions': related_questions,
        'breadcrumbs': [
            {'name': 'Home', 'url': '/', 'icon': True},
            {'name': 'SkillHub Q&A', 'url': '/questions/'},
            {'name': question.title[:30] + '...' if len(question.title) > 30 else question.title, 'url': None},
        ],
    }

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return render(request, 'skillhub/partials/modal_comment.html', context)

    return render(request, 'questions/detail.html', context)


@login_required
def ask_question_view(request):
    """Ask a new question with optional image attachment."""
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        content = request.POST.get('content', '').strip()
        skill_category = request.POST.get('skill_category', '')
        image = request.FILES.get('image')

        if image:
            try:
                image = validate_question_image(image)
            except ValidationError as exc:
                if is_ajax:
                    message = exc.messages[0] if exc.messages else 'The uploaded image could not be validated.'
                    return JsonResponse({'success': False, 'error': message}, status=400)
                return render(request, 'questions/ask.html', {
                    'error': exc.messages[0] if exc.messages else 'The uploaded image could not be validated.',
                    'title': title,
                    'content': content,
                })

        repost_id = request.POST.get('repost_id')

        if title and content:
            try:
                question = create_question_post(
                    user=request.user,
                    title=title,
                    content=content,
                    skill_category=skill_category,
                    image=image,
                    repost_id=repost_id,
                    on_created=push_hub_post_created,
                )
                if is_ajax:
                    return JsonResponse({
                        'success': True,
                        'id': question.pk,
                        'skill_category': question.skill_category or '',
                    }, status=201)
                return redirect('question_detail', pk=question.pk)
            except ValidationError as exc:
                if is_ajax:
                    message = exc.messages[0] if exc.messages else 'The uploaded image could not be validated.'
                    return JsonResponse({'success': False, 'error': message}, status=400)
                return render(request, 'questions/ask.html', {
                    'error': exc.messages[0] if exc.messages else 'The uploaded image could not be validated.',
                    'title': title,
                    'content': content,
                })
            except Exception:
                logger.exception("Failed to create SkillHub question for user_id=%s", request.user.id)
                if is_ajax:
                    return JsonResponse({
                        'success': False,
                        'error': 'We could not publish this post. Please try another image or post without the image.',
                    }, status=500)
                raise
        else:
            if is_ajax:
                return JsonResponse({'success': False, 'error': 'Please fill in all required fields'}, status=400)
            return render(request, 'questions/ask.html', {'error': 'Please fill in all required fields'})

    repost_id = request.GET.get('repost')
    original_post = None
    if repost_id:
        original_post = get_object_or_404(Question, pk=repost_id)

    return render(request, 'questions/ask.html', {'original_post': original_post})

@login_required
def toggle_question_upvote(request, pk):
    """Toggle upvote for a question (AJAX) - OPTIMIZED."""
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid method'}, status=405)

    question = get_object_or_404(Question, pk=pk)
    voted, new_count = toggle_question_vote(
        question=question,
        user=request.user,
        on_like_updated=push_hub_post_like_updated,
    )

    return JsonResponse({
        'success': True,
        'voted': voted,
        'new_count': new_count
    })


@login_required
def toggle_save_question_view(request, pk):
    """Toggle save/bookmark for a question (AJAX)."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    question = get_object_or_404(Question, pk=pk)
    saved_state = toggle_saved_question(question=question, user=request.user)

    return JsonResponse({'success': True, 'saved': saved_state})


@login_required
def upvote_answer_view(request, pk):
    """Toggle upvote for an answer (AJAX) - OPTIMIZED."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    answer = get_object_or_404(Answer, pk=pk)
    voted, new_count = toggle_answer_vote(answer=answer, user=request.user)

    return JsonResponse({
        'success': True,
        'voted': voted,
        'new_count': new_count
    })


@login_required
def accept_answer_view(request, pk):
    """Mark an answer as accepted. Only question author can do this."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    answer = get_object_or_404(Answer, pk=pk)
    accepted, error = accept_answer(answer=answer, user=request.user)
    if not accepted:
        return JsonResponse({'error': error}, status=403)

    return JsonResponse({'success': True})


@login_required
def repost_question_api(request, pk):
    """
    API endpoint to create a spread (repost) of a question.
    Creates a new question that references the original.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    try:
        original_question = get_object_or_404(Question, pk=pk)
        spread = repost_question(
            original_question=original_question,
            user=request.user,
            on_created=push_hub_post_created,
        )

        return JsonResponse({
            'success': True,
            'spread_id': spread.id,
            'message': 'Spread created successfully'
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


def skill_hub_view(request):
    """
    Reddit-style feed for questions, discussions, and case law.
    Features: Infinite scroll, image attachments, auto-refresh
    """
    sort_by = request.GET.get('sort', 'new')  # hot, new, top
    filter_by = request.GET.get('filter', 'all')  # all, questions, discussions
    search_query = request.GET.get('q', '').strip()
    questions = skillhub_feed_queryset(request.GET, request.user)
    questions_page, has_more, next_page = paginated_feed_items(questions, request.GET)

    # AJAX request for infinite scroll
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        from django.template.loader import render_to_string
        html = render_to_string('skillhub/partials/feed_post_list.html', {
            'questions': questions_page,
            'user': request.user
        }, request=request)
        return JsonResponse({
            'html': html,
            'has_more': has_more,
            'next_page': next_page
        })

    total_posts = Question.objects.count()

    # Advertisements
    import random

    from django.utils import timezone

    active_ads = Advertisement.objects.filter(
        is_active=True,
        start_time__lte=timezone.now(),
        end_time__gte=timezone.now()
    )
    active_ad = random.choice(list(active_ads)) if active_ads.exists() else None

    if active_ad:
        active_ad.views += 1
        active_ad.save()

    context = {
        'questions': questions_page,
        'has_more': has_more,
        'next_page': 2,
        'current_sort': sort_by,
        'current_filter': filter_by,
        'search_query': search_query,
        'top_contributors': top_contributors(),
        'trending_areas': trending_skill_categories(),
        'total_posts': total_posts,
        'online_users': online_user_count(),
        'active_ad': active_ad,
        'skill_categories': CreatorProfile.Skill.choices,
    }
    return render(request, 'skillhub/feed.html', context)


def skill_hub_post_partial_view(request, pk):
    """Return one personalized SkillHub post card for live-feed insertion."""
    question = get_object_or_404(personalized_hub_post_queryset(request.user), pk=pk)
    from django.template.loader import render_to_string
    html = render_to_string(
        'skillhub/partials/feed_post_list.html',
        {'questions': [question], 'user': request.user},
        request=request,
    )
    return JsonResponse({
        'html': html,
        'id': question.id,
        'skill_category': question.skill_category or '',
    })


def skill_hub_like_counts_view(request):
    """Return authoritative like counts for visible posts after a socket reconnect."""
    question_ids = parse_question_ids(request.GET.get('ids', ''))

    if not question_ids:
        return JsonResponse({'posts': []})

    questions = question_like_count_queryset(question_ids, request.user)

    return JsonResponse({
        'posts': [
            {
                'id': question.pk,
                'like_count': question.vote_count,
                'comment_count': question.comment_count,
                'liked': bool(getattr(question, 'is_liked', False)),
            }
            for question in questions
        ],
    })




