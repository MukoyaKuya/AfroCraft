from datetime import timedelta

from django.core.cache import cache
from django.db.models import Case, Count, Exists, IntegerField, OuterRef, Prefetch, Q, Value, When
from django.urls import reverse
from django.utils import timezone

from common.time_utils import precise_relative_time
from community.models import Answer, Notification, Question, SavedQuestion
from content.models import Article
from jobs.selectors import visible_jobs_for_user
from messaging.models import Message
from users.models import User


def notifications_for_user(user):
    return Notification.objects.filter(recipient=user).order_by("-created_at")


def unread_notifications_for_user(user):
    return Notification.objects.filter(recipient=user, is_read=False)


def unread_notification_count(user):
    return unread_notifications_for_user(user).count()


def recent_notifications_for_user(user, *, limit=5):
    return list(notifications_for_user(user)[:limit])


def get_user_notification(notification_id, user):
    return Notification.objects.get(pk=notification_id, recipient=user)


def unread_message_count(user):
    return Message.objects.filter(recipient=user, is_read=False).count()


def matching_open_jobs_count(user):
    if not user.is_creator:
        return 0

    jobs, _scope = visible_jobs_for_user(user)
    return jobs.count()


def questions_list_queryset(params, user):
    questions = Question.objects.select_related("author", "author__creator_profile").annotate(
        vote_count=Count("votes", distinct=True),
        answers_total=Count("answers", distinct=True),
    )

    query = params.get("q")
    if query:
        questions = questions.filter(Q(title__icontains=query) | Q(content__icontains=query))

    category = params.get("category")
    if category:
        questions = questions.filter(skill_category=category)

    sort_by = params.get("sort", "newest")
    if sort_by == "popular":
        questions = questions.order_by("-vote_count", "-created_at")
    elif sort_by == "unanswered":
        questions = questions.filter(answers_total=0).order_by("-created_at")
    else:
        questions = questions.order_by("-created_at")

    if user.is_authenticated:
        questions = questions.prefetch_related("votes")

    return questions


def question_detail_queryset():
    return (
        Question.objects.select_related("author")
        .prefetch_related(
            "answers__author",
            "answers__votes",
            "answers__replies__author",
            "answers__replies__votes",
            "votes",
        )
        .annotate(vote_count=Count("votes"))
    )


def related_questions_for(question, *, limit=5):
    if not question.skill_category:
        return Question.objects.none()
    return Question.objects.filter(skill_category=question.skill_category).exclude(pk=question.pk).order_by("-created_at")[
        :limit
    ]


def skillhub_feed_queryset(params, user):
    sort_by = params.get("sort", "new")
    filter_by = params.get("filter", "all")
    search_query = params.get("q", "").strip()

    answer_feed_qs = (
        Answer.objects.select_related("author", "author__creator_profile")
        .prefetch_related(
            "votes",
            "replies__author",
            "replies__author__creator_profile",
            "replies__votes",
        )
    )
    questions = (
        Question.objects.select_related(
            "author",
            "author__creator_profile",
            "repost_of",
            "repost_of__author",
            "repost_of__author__creator_profile",
        )
        .annotate(
            vote_count=Count("votes", distinct=True),
            comment_count=Count("answers", distinct=True),
        )
        .prefetch_related("votes", Prefetch("answers", queryset=answer_feed_qs))
    )

    if search_query:
        questions = questions.filter(Q(title__icontains=search_query) | Q(content__icontains=search_query))

    if user.is_authenticated:
        questions = questions.annotate(
            is_saved=Exists(SavedQuestion.objects.filter(question=OuterRef("pk"), user=user)),
            is_liked=Exists(Question.votes.through.objects.filter(question_id=OuterRef("pk"), user_id=user.id)),
        )

    if filter_by and filter_by != "all":
        if filter_by == "saved" and user.is_authenticated:
            questions = questions.filter(saved_by__user=user)
        else:
            questions = questions.filter(skill_category=filter_by)

    if sort_by in ["new", "recent"]:
        return questions.order_by("-created_at")
    if sort_by == "top":
        return questions.order_by("-vote_count", "-created_at")

    recent_cutoff = timezone.now() - timedelta(days=7)
    return questions.annotate(
        is_recent=Case(
            When(created_at__gte=recent_cutoff, then=Value(1)),
            default=Value(0),
            output_field=IntegerField(),
        ),
    ).order_by("-is_recent", "-vote_count", "-created_at")


def paginated_feed_items(queryset, params, *, per_page=10):
    try:
        page = max(int(params.get("page", 1)), 1)
    except (TypeError, ValueError):
        page = 1

    start = (page - 1) * per_page
    end = start + per_page
    items_window = list(queryset[start : end + 1])
    return items_window[:per_page], len(items_window) > per_page, page + 1


def top_contributors(*, limit=5):
    cache_key = f"community:top_contributors:{limit}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    result = list(User.objects.annotate(
        total_answers=Count("answers"),
        total_votes=Count("voted_questions"),
    ).order_by("-total_answers")[:limit])
    cache.set(cache_key, result, 300)
    return result


def trending_skill_categories(*, limit=5):
    cache_key = f"community:trending_areas:{limit}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    result = list(Question.objects.values("skill_category").annotate(count=Count("id")).order_by("-count")[:limit])
    cache.set(cache_key, result, 300)
    return result


def online_user_count():
    if hasattr(User, "last_activity"):
        return User.objects.filter(last_activity__gte=timezone.now() - timedelta(minutes=15)).count()
    return 12


def personalized_hub_post_queryset(user):
    questions = (
        Question.objects.select_related(
            "author",
            "repost_of",
            "repost_of__author",
        )
        .annotate(
            vote_count=Count("votes", distinct=True),
            comment_count=Count("answers", distinct=True),
        )
        .prefetch_related("votes")
    )

    if user.is_authenticated:
        questions = questions.annotate(
            is_saved=Exists(SavedQuestion.objects.filter(question=OuterRef("pk"), user=user)),
            is_liked=Exists(Question.votes.through.objects.filter(question_id=OuterRef("pk"), user_id=user.id)),
        )
    return questions


def parse_question_ids(raw_ids, *, limit=100):
    question_ids = []
    for value in raw_ids.split(",")[:limit]:
        try:
            question_ids.append(int(value))
        except (TypeError, ValueError):
            continue
    return question_ids


def question_like_count_queryset(question_ids, user):
    questions = Question.objects.filter(pk__in=question_ids).annotate(
        vote_count=Count("votes", distinct=True),
        comment_count=Count("answers", distinct=True),
    )
    if user.is_authenticated:
        questions = questions.annotate(
            is_liked=Exists(
                Question.votes.through.objects.filter(
                    question_id=OuterRef("pk"),
                    user_id=user.pk,
                ),
            ),
        )
    return questions


def notification_payload(notification):
    return {
        "id": notification.id,
        "title": notification.title,
        "message": notification.message,
        "link": notification.link,
        "created_at": notification.created_at.strftime("%Y-%m-%d %H:%M"),
        "is_read": notification.is_read,
    }


def hub_update_payload(limit=3):
    """Return recent SkillHub updates from articles, questions, and answers.  Cached for 120 s."""
    cache_key = f"community:hub_updates:{limit}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    updates = []

    for article in Article.objects.filter(is_published=True).order_by("-created_at")[:5]:
        updates.append({
            "type": "article",
            "title": article.title,
            "url": reverse("article_detail", kwargs={"slug": article.slug}),
            "timestamp": article.created_at,
            "meta": f"{article.views} reader{'s' if article.views != 1 else ''}",
        })

    questions = Question.objects.annotate(
        comment_count=Count("answers", distinct=True)
    ).order_by("-created_at")[:5]
    for question in questions:
        updates.append({
            "type": "post",
            "title": question.title,
            "url": reverse("question_detail", kwargs={"pk": question.pk}),
            "timestamp": question.created_at,
            "meta": (
                f"{question.comment_count} comment{'s' if question.comment_count != 1 else ''}"
                f" • {question.views} view{'s' if question.views != 1 else ''}"
            ),
        })

    answers = Answer.objects.select_related("question").order_by("-created_at")[:5]
    for answer in answers:
        question = answer.question
        comment_count = question.answers.count()
        updates.append({
            "type": "comment",
            "title": question.title,
            "url": reverse("question_detail", kwargs={"pk": question.pk}),
            "timestamp": answer.created_at,
            "meta": (
                f"New comment • {comment_count} comment{'s' if comment_count != 1 else ''}"
                f" • {question.views} view{'s' if question.views != 1 else ''}"
            ),
        })

    updates.sort(key=lambda item: item["timestamp"], reverse=True)

    data = []
    seen_urls = set()
    for item in updates:
        if item["url"] in seen_urls:
            continue
        seen_urls.add(item["url"])
        data.append({
            "title": item["title"],
            "url": item["url"],
            "type": item["type"],
            "meta": f"{precise_relative_time(item['timestamp'])} • {item['meta']}",
        })
        if len(data) == limit:
            break

    cache.set(cache_key, data, 120)
    return data
