from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path
from django.views.generic import TemplateView

from sitewide.views.diagnostic import simple_test_view, template_test_view
from sitewide.views.general import home_view
from sitewide.views.health import health_check_view, readiness_check_view
from sitewide.views.pwa import (
    assetlinks_view,
    manifest_view,
    offline_view,
    service_worker_view,
)

urlpatterns = [
    path('', home_view, name='home'),
    path('services/', include('services.urls')),
    path('diagnostic/template-test/', template_test_view, name='template_test'),
    path('diagnostic/simple-test/', simple_test_view, name='simple_test'),
    path('test/404/', TemplateView.as_view(template_name='404.html'), name='test_404'),
    path('test/500/', TemplateView.as_view(template_name='500.html'), name='test_500'),
    path('sw.js', service_worker_view, name='service_worker'),
    path('manifest.json', manifest_view, name='manifest'),
    path('.well-known/assetlinks.json', assetlinks_view, name='assetlinks'),
    path('offline/', offline_view, name='offline'),
    path('health/', health_check_view, name='health_check'),
    path('ready/', readiness_check_view, name='readiness_check'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
