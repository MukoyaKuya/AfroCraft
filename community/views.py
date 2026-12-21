from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from community.models import Notification

from . import qa as qa_views
from . import services
from .selectors import (
    get_user_notification,
    hub_update_payload,
    matching_open_jobs_count,
    notification_payload,
    notifications_for_user,
    recent_notifications_for_user,
    unread_message_count,
    unread_notification_count,
)


def _delegate(view_func):
    @wraps(view_func)
    def view(request, *args, **kwargs):
        return view_func(request, *args, **kwargs)

    view.__module__ = __name__
    return view


questions_list_view = _delegate(qa_views.questions_list_view)
question_detail_view = _delegate(qa_views.question_detail_view)
ask_question_view = _delegate(qa_views.ask_question_view)
toggle_question_upvote = _delegate(qa_views.toggle_question_upvote)
toggle_save_question_view = _delegate(qa_views.toggle_save_question_view)
repost_question_api = _delegate(qa_views.repost_question_api)
upvote_answer_view = _delegate(qa_views.upvote_answer_view)
accept_answer_view = _delegate(qa_views.accept_answer_view)


@login_required
def notifications_view(request):
    page_obj = Paginator(notifications_for_user(request.user), 30).get_page(request.GET.get("page"))
    return render(
        request,
        "community/notifications.html",
        {
            "notifications": page_obj,
            "unread_count": unread_notification_count(request.user),
        },
    )


@login_required
def mark_notification_read_view(request, pk):
    try:
        notification = get_user_notification(pk, request.user)
    except Notification.DoesNotExist:
        raise Http404("No Notification matches the given query.") from None

    services.mark_notification_read(notification)
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"status": "success"})

    if notification.link:
        return redirect(notification.link)
    return redirect("notifications")


@login_required
@require_POST
def mark_all_notifications_read_view(request):
    services.mark_all_notifications_read(request.user)
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"status": "success"})
    return redirect("notifications")


@login_required
def get_notifications(request):
    return JsonResponse(
        {
            "unread_count": unread_notification_count(request.user),
            "notifications": [
                notification_payload(notification)
                for notification in recent_notifications_for_user(request.user)
            ],
        }
    )


@login_required
def get_notifications_badge(request):
    unread_count = unread_notification_count(request.user)
    if unread_count == 0:
        html = '<span id="notif-badge" class="hidden absolute top-0 right-0 h-4 min-w-[1rem] px-1 bg-red-600 text-white text-[10px] font-bold rounded-full flex items-center justify-center transform translate-x-1/4 -translate-y-1/2 ring-2 ring-white z-10">0</span>'
        return HttpResponse(html)

    display = "99+" if unread_count > 99 else str(unread_count)
    html = f'''<span id="notif-badge" class="absolute top-0 right-0 h-4 min-w-[1rem] px-1 bg-red-600 text-white text-[10px] font-bold rounded-full flex items-center justify-center transform translate-x-1/4 -translate-y-1/2 ring-2 ring-white z-10">
        {display}
    </span>'''
    return HttpResponse(html)


@login_required
def get_new_jobs_count(request):
    return JsonResponse({"count": matching_open_jobs_count(request.user)})


@login_required
def get_user_status(request):
    return JsonResponse(
        {
            "notif_count": unread_notification_count(request.user),
            "msg_count": unread_message_count(request.user),
            "jobs_count": matching_open_jobs_count(request.user),
        }
    )


def get_hub_updates(request):
    response = JsonResponse({"updates": hub_update_payload()})
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response["Pragma"] = "no-cache"
    return response
skill_hub_post_partial_view = _delegate(qa_views.skill_hub_post_partial_view)
skill_hub_like_counts_view = _delegate(qa_views.skill_hub_like_counts_view)
skill_hub_view = _delegate(qa_views.skill_hub_view)
