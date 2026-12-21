"""Tests for AbuseThrottleMiddleware soft/hard burst controls."""

from __future__ import annotations

import pytest
from django.core.cache import cache
from django.http import HttpResponse
from django.test import RequestFactory

from security.middleware import AbuseThrottleMiddleware
from security.models import BlockedIP


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def abuse_settings(settings):
    settings.ABUSE_THROTTLE_ENABLED = True
    settings.ABUSE_WINDOW_SECONDS = 60
    settings.ABUSE_SOFT_LIMIT = 3
    settings.ABUSE_HARD_LIMIT = 5
    settings.ABUSE_BLOCK_MINUTES = 15
    return settings


@pytest.fixture
def middleware():
    return AbuseThrottleMiddleware(lambda request: HttpResponse("ok"))


def _get(factory: RequestFactory, path: str, ip: str):
    return factory.get(path, REMOTE_ADDR=ip)


@pytest.mark.django_db
class TestAbuseThrottleMiddleware:
    def test_soft_limit_returns_429(self, abuse_settings, middleware):
        factory = RequestFactory()
        ip = "203.0.113.10"

        for _ in range(3):
            assert middleware(_get(factory, "/", ip)).status_code == 200

        response = middleware(_get(factory, "/", ip))
        assert response.status_code == 429
        assert BlockedIP.objects.filter(ip_address=ip).count() == 0

    def test_hard_limit_temp_blocks_ip(self, abuse_settings, middleware):
        factory = RequestFactory()
        ip = "203.0.113.20"

        statuses = [middleware(_get(factory, "/", ip)).status_code for _ in range(6)]
        assert 429 in statuses
        assert BlockedIP.objects.filter(ip_address=ip, is_active=True).exists()

    def test_loopback_never_throttled(self, abuse_settings, middleware):
        factory = RequestFactory()
        ip = "127.0.0.1"
        for _ in range(10):
            assert middleware(_get(factory, "/", ip)).status_code == 200
        assert BlockedIP.objects.filter(ip_address=ip).count() == 0

    def test_webhook_path_exempt(self, abuse_settings, middleware):
        factory = RequestFactory()
        ip = "203.0.113.30"
        for _ in range(10):
            response = middleware(_get(factory, "/webhooks/mpesa/appointment/", ip))
            assert response.status_code == 200
        assert BlockedIP.objects.filter(ip_address=ip).count() == 0


def test_websocket_connection_cap(settings):
    from common.websocket_abuse import register_ws_connection, release_ws_connection

    settings.WS_CONNECTION_CAP_ENABLED = True
    settings.WS_MAX_CONNECTIONS_PER_IP = 2

    ip = "203.0.113.40"
    channel = "testchan"
    assert register_ws_connection(ip, channel) is True
    assert register_ws_connection(ip, channel) is True
    assert register_ws_connection(ip, channel) is False
    release_ws_connection(ip, channel)
    assert register_ws_connection(ip, channel) is True


def test_honeypot_redirects_when_filled():
    from django.contrib.auth.models import AnonymousUser
    from django.http import HttpResponse
    from django.test import RequestFactory

    from common.decorators import check_honeypot

    @check_honeypot()
    def view(request):
        return HttpResponse("ok")

    factory = RequestFactory()
    clean = factory.post("/client/login/", data={"username": "a", "password": "b"})
    clean.user = AnonymousUser()
    assert view(clean).status_code == 200

    filled = factory.post(
        "/client/login/",
        data={"username": "a", "password": "b", "website": "http://spam.example"},
    )
    filled.user = AnonymousUser()
    response = view(filled)
    assert response.status_code == 302
