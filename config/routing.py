from django.urls import path

from community.consumers import NotificationConsumer, SkillHubFeedConsumer
from jobs.consumers import JobBoardConsumer
from messaging.consumers import ChatConsumer
from workrooms.consumers import VideoConsultConsumer

websocket_urlpatterns = [
    path('ws/messages/<int:user_id>/', ChatConsumer.as_asgi()),
    path('ws/notifications/', NotificationConsumer.as_asgi()),
    path('ws/skillhub/', SkillHubFeedConsumer.as_asgi()),
    path('ws/jobboard/', JobBoardConsumer.as_asgi()),
    path('ws/video-consult/<int:workroom_id>/', VideoConsultConsumer.as_asgi()),
]
