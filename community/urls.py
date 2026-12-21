from django.urls import path

from community.feeds import LatestQuestionsFeed

from . import views

urlpatterns = [
    path("qa/", views.questions_list_view, name="qa_home"),
    path("questions/", views.questions_list_view, name="questions_list"),
    path("questions/<int:pk>/", views.question_detail_view, name="question_detail"),
    path("questions/ask/", views.ask_question_view, name="ask_question"),
    path("questions/<int:pk>/upvote/", views.toggle_question_upvote, name="toggle_question_upvote"),
    path("questions/<int:pk>/save/", views.toggle_save_question_view, name="toggle_save_question"),
    path("questions/<int:pk>/spread/", views.repost_question_api, name="repost_question"),
    path("answers/<int:pk>/upvote/", views.upvote_answer_view, name="upvote_answer"),
    path("answers/<int:pk>/accept/", views.accept_answer_view, name="accept_answer"),
    path("feed/rss/", LatestQuestionsFeed(), name="rss_feed"),
    path("notifications/", views.notifications_view, name="notifications"),
    path("notifications/<int:pk>/read/", views.mark_notification_read_view, name="mark_notification_read"),
    path("notifications/mark-all-read/", views.mark_all_notifications_read_view, name="mark_all_notifications_read"),
    path("web/notifications/", views.get_notifications, name="get_notifications"),
    path("web/notifications/badge/", views.get_notifications_badge, name="get_notifications_badge"),
    path("web/notifications/mark-all-read/", views.mark_all_notifications_read_view, name="mark_all_notifications_read"),
    path("web/notifications/unread/", views.get_notifications, name="get_unread_notifications"),
    path("web/jobs/count/", views.get_new_jobs_count, name="get_new_jobs_count"),
    path("web/user/status/", views.get_user_status, name="get_user_status"),
    path("web/skill-hub/updates/", views.get_hub_updates, name="skill_hub_updates"),
    path("web/skill-hub/posts/<int:pk>/", views.skill_hub_post_partial_view, name="skill_hub_post_partial"),
    path("web/skill-hub/like-counts/", views.skill_hub_like_counts_view, name="skill_hub_like_counts"),
    path("skill-hub/", views.skill_hub_view, name="skill_hub"),
]
