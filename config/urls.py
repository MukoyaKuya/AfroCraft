"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
"""
import importlib.util

from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

from accounts import socialauth
from api.urls import api as ujuzi_api
from api.views import api_docs_view
from security.protected_media import protected_creators_media_view, protected_reports_media_view

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/google/login/', socialauth.google_oauth2_login, name='google_login'),
    path('accounts/google/login/callback/', socialauth.google_oauth2_callback, name='google_callback'),
    path('accounts/google/login/token/', socialauth.login_by_token, name='google_login_by_token'),
    path('accounts/', include('allauth.urls')),
    path('api/v1/', include((ujuzi_api.urls[0], 'ninja'), namespace='api-v1')),
    path('api/v1/docs/', api_docs_view, name='api-docs'),
    
    # ── Domain App URLs ────────────────────────────────────────
    path('', include('admin_portal.urls')),
    path('', include('ai_assistant.urls')),
    path('', include('accounts.urls')),
    path('', include('profiles.urls')),
    path('', include('bookings.urls')),
    path('', include('community.urls')),
    path('', include('content.urls')),
    path('', include('messaging.urls')),
    path('', include('payments.urls')),
    path('', include('jobs.urls')),
    path('', include('documents.urls')),
    path('', include('marketplace.urls')),
    path('', include('retainers.urls')),
    path('', include('workrooms.urls')),
    path('', include('security.urls')),
    path('media/creators/documents/<path:path>', protected_creators_media_view, name='protected_creators_media'),
    path('media/reports/<path:path>', protected_reports_media_view, name='protected_reports_media'),

    path('', include('sitewide.urls')),
]

if importlib.util.find_spec('django_ckeditor_5'):
    urlpatterns.append(path('ckeditor5/', include('django_ckeditor_5.urls')))

# Custom Error Handlers
handler403 = 'sitewide.views.errors.handler403'
handler404 = 'sitewide.views.errors.handler404'
handler500 = 'sitewide.views.errors.handler500'

if settings.DEBUG:
    urlpatterns += [
        re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
    ]
    if getattr(settings, 'ENABLE_PROFILING', False):
        urlpatterns.append(path('silk/', include('silk.urls', namespace='silk')))  # SQL query profiling
else:
    # In production, media should be served by the storage backend (GCS/S3) or via authenticated views.
    pass
