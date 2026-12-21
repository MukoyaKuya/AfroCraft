from django.urls import path

from ai_assistant import views

urlpatterns = [
    path('ai/chat/', views.chat_view, name='ai_chat'),
    path('web/ai/chat/', views.chat_api_view, name='ai_chat_api'),
    path('web/ai/chat/status/<uuid:session_id>/', views.chat_status_view, name='ai_chat_status'),
]
