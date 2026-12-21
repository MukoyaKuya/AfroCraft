import os

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import cache_control


def offline_view(request):
    return render(request, 'pwa/offline.html')


@cache_control(max_age=0, no_cache=True, no_store=True, must_revalidate=True)
def service_worker_view(request):
    sw_path = os.path.join(settings.BASE_DIR, 'static', 'sw.js')

    try:
        with open(sw_path, encoding='utf-8') as handle:
            sw_content = handle.read()

        return HttpResponse(
            sw_content,
            content_type='application/javascript',
            headers={'Service-Worker-Allowed': '/'},
        )
    except FileNotFoundError:
        return HttpResponse(
            '// Service worker not found',
            content_type='application/javascript',
            status=404,
        )


@cache_control(max_age=86400)
def manifest_view(request):
    manifest_path = os.path.join(settings.BASE_DIR, 'static', 'manifest.json')

    try:
        with open(manifest_path, encoding='utf-8') as handle:
            manifest_content = handle.read()

        return HttpResponse(
            manifest_content,
            content_type='application/manifest+json',
        )
    except FileNotFoundError:
        return HttpResponse(
            '{}',
            content_type='application/manifest+json',
            status=404,
        )


def assetlinks_view(request):
    data = [{
        "relation": ["delegate_permission/common.handle_all_urls"],
        "target": {
            "namespace": "android_app",
            "package_name": settings.ANDROID_PACKAGE_NAME,
            "sha256_cert_fingerprints": settings.ANDROID_SHA256_FINGERPRINTS,
        },
    }]
    return JsonResponse(data, safe=False)
