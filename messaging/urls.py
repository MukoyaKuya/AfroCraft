from django.urls import path

from . import views

urlpatterns = [
    path("messages/", views.inbox_view, name="inbox"),
    path("messages/<int:user_id>/", views.conversation_view, name="conversation"),
    path("messages/<int:user_id>/send/", views.send_message_view, name="send_message"),
]

