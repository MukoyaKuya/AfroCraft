from django.http import HttpRequest
from django.test import RequestFactory, SimpleTestCase, override_settings


class ClientIPTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def _request(self, remote_addr: str, forwarded_for: str | None = None) -> HttpRequest:
        meta = {"REMOTE_ADDR": remote_addr}
        if forwarded_for is not None:
            meta["HTTP_X_FORWARDED_FOR"] = forwarded_for
        return self.factory.get("/", **meta)

    @override_settings(TRUSTED_PROXY_IPS=("127.0.0.1", "::1"))
    def test_ignores_spoofed_forwarded_for_from_untrusted_peer(self):
        from common.client_ip import get_client_ip

        request = self._request("203.0.113.10", "1.2.3.4")
        self.assertEqual(get_client_ip(request), "203.0.113.10")

    @override_settings(TRUSTED_PROXY_IPS=("127.0.0.1", "::1", "10.0.0.0/8"))
    def test_trusts_forwarded_for_from_trusted_proxy(self):
        from common.client_ip import get_client_ip

        request = self._request("10.0.0.5", "203.0.113.10, 10.0.0.5")
        self.assertEqual(get_client_ip(request), "203.0.113.10")

    @override_settings(TRUSTED_PROXY_IPS=("127.0.0.1",))
    def test_falls_back_to_remote_addr_when_forwarded_for_missing(self):
        from common.client_ip import get_client_ip

        request = self._request("127.0.0.1")
        self.assertEqual(get_client_ip(request), "127.0.0.1")

    @override_settings(TRUSTED_PROXY_IPS=("127.0.0.1",))
    def test_rejects_invalid_forwarded_for_value(self):
        from common.client_ip import get_client_ip

        request = self._request("127.0.0.1", "not-an-ip")
        self.assertEqual(get_client_ip(request), "127.0.0.1")
