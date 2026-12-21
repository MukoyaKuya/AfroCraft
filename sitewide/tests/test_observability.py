from unittest.mock import Mock, patch

from django.test import TestCase, override_settings
from django.urls import reverse


class RequestIDMiddlewareTests(TestCase):
    def test_response_gets_generated_request_id(self):
        response = self.client.get(reverse('health_check'))

        self.assertEqual(response.status_code, 200)
        self.assertRegex(response['X-Request-ID'], r'^[0-9a-f]{32}$')
        self.assertEqual(response.json()['request_id'], response['X-Request-ID'])

    def test_incoming_request_id_is_preserved(self):
        response = self.client.get(reverse('health_check'), HTTP_X_REQUEST_ID='trace-123')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['X-Request-ID'], 'trace-123')
        self.assertEqual(response.json()['request_id'], 'trace-123')


class HealthEndpointTests(TestCase):
    def test_health_is_lightweight_liveness(self):
        response = self.client.get(reverse('health_check'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'ok')
        self.assertNotIn('services', response.json())

    @override_settings(CELERY_BROKER_URL='memory://')
    @patch('sitewide.views.health.cache')
    @patch('sitewide.views.health.connections')
    @patch('celery.app.control.Inspect.stats')
    def test_readiness_reports_dependency_statuses(self, stats, connections, cache):
        stats.return_value = {'worker@example': {}}
        connections.__getitem__.return_value.cursor.return_value = Mock()
        cache.get.return_value = 'pong'

        response = self.client.get(reverse('readiness_check'), HTTP_X_REQUEST_ID='ready-123')

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload['request_id'], 'ready-123')
        self.assertEqual(payload['services']['database'], 'ok')
        self.assertEqual(payload['services']['cache'], 'ok')
        self.assertEqual(payload['services']['celery'], 'ok')
