"""
Locust load test for Ujuzi.Space realtime user journeys.

Run the app with LOAD_TEST_AI_MOCK=True before using this script so AI chat
requests do not call external providers.
"""
import json
import os
import random
import re
import time
from contextlib import suppress
from urllib.parse import urlparse

from locust import HttpUser, between, events, task

try:
    import gevent
    import websocket
except ImportError:
    gevent = None
    websocket = None


LOAD_PASSWORD = os.getenv("LOAD_TEST_PASSWORD", "LoadTest123!")
CLIENT_COUNT = int(os.getenv("LOAD_TEST_CLIENTS", "50"))
AI_MESSAGES = [
    "I need a logo and brand identity for my bakery.",
    "Can someone build a website with M-Pesa checkout?",
    "I want a Figma prototype for my mobile app.",
    "I need a 60-second product video for Instagram.",
    "Help me plan an SEO content calendar.",
]
POST_ID_PATTERN = re.compile(r"/questions/(\d+)/")
MESSAGE_LINK_PATTERN = re.compile(r"/messages/(\d+)/")
CSRF_PATTERN = re.compile(r'name="csrfmiddlewaretoken" value="([^"]+)"')


def csrf_from_response(response):
    match = CSRF_PATTERN.search(response.text or "")
    return match.group(1) if match else ""


def ws_base_url(http_host):
    parsed = urlparse(http_host)
    scheme = "wss" if parsed.scheme == "https" else "ws"
    return f"{scheme}://{parsed.netloc}"


class UjuziUser(HttpUser):
    wait_time = between(1, 4)

    def on_start(self):
        self.post_ids = []
        self.message_partner_ids = []
        self.sockets = []
        self.socket_greenlets = []
        self.username = f"load_client_{random.randint(1, CLIENT_COUNT):03d}"
        self.login()
        self.discover_ids()
        self.open_realtime_sockets()

    def on_stop(self):
        for sock in self.sockets:
            with suppress(Exception):
                sock.close()
        for greenlet in self.socket_greenlets:
            with suppress(Exception):
                greenlet.kill()

    def csrf_headers(self):
        token = self.client.cookies.get("csrftoken", "")
        return {
            "X-CSRFToken": token,
            "X-Requested-With": "XMLHttpRequest",
        }

    def login(self):
        response = self.client.get("/client/login/", name="GET /client/login/")
        csrf = csrf_from_response(response) or self.client.cookies.get("csrftoken", "")
        login_response = self.client.post(
            "/client/login/",
            data={
                "username": self.username,
                "password": LOAD_PASSWORD,
                "csrfmiddlewaretoken": csrf,
            },
            headers={"X-CSRFToken": csrf},
            name="POST /client/login/",
            allow_redirects=False,
        )
        if login_response.status_code not in {200, 302}:
            raise RuntimeError(f"Login failed for {self.username}: HTTP {login_response.status_code}")

    def discover_ids(self):
        response = self.client.get("/skill-hub/", name="GET /skill-hub/")
        self.post_ids = sorted({int(value) for value in POST_ID_PATTERN.findall(response.text or "")})

        inbox = self.client.get("/messages/", name="GET /messages/")
        self.message_partner_ids = sorted({int(value) for value in MESSAGE_LINK_PATTERN.findall(inbox.text or "")})

    def open_realtime_sockets(self):
        if websocket is None or gevent is None:
            return

        cookie_header = "; ".join(f"{key}={value}" for key, value in self.client.cookies.get_dict().items())
        headers = [f"Cookie: {cookie_header}"] if cookie_header else []
        base = ws_base_url(self.host)

        self.open_socket(f"{base}/ws/notifications/", headers, "WS /ws/notifications/")
        self.open_socket(f"{base}/ws/skillhub/", headers, "WS /ws/skillhub/")

        if self.message_partner_ids:
            partner_id = random.choice(self.message_partner_ids)
            self.open_socket(f"{base}/ws/messages/{partner_id}/", headers, "WS /ws/messages/:id/")

    def open_socket(self, url, headers, name):
        start = time.time()
        try:
            sock = websocket.create_connection(url, header=headers, timeout=5)
            self.sockets.append(sock)
            events.request.fire(
                request_type="WS",
                name=name,
                response_time=(time.time() - start) * 1000,
                response_length=0,
                exception=None,
            )
            self.socket_greenlets.append(gevent.spawn(self.receive_loop, sock, name))
        except Exception as exc:
            events.request.fire(
                request_type="WS",
                name=name,
                response_time=(time.time() - start) * 1000,
                response_length=0,
                exception=exc,
            )

    def receive_loop(self, sock, name):
        while True:
            start = time.time()
            try:
                payload = sock.recv()
                events.request.fire(
                    request_type="WS",
                    name=f"{name} receive",
                    response_time=(time.time() - start) * 1000,
                    response_length=len(payload or ""),
                    exception=None,
                )
            except Exception as exc:
                events.request.fire(
                    request_type="WS",
                    name=f"{name} receive",
                    response_time=(time.time() - start) * 1000,
                    response_length=0,
                    exception=exc,
                )
                break

    @task(8)
    def browse_skillhub(self):
        self.client.get("/skill-hub/", name="GET /skill-hub/")

    @task(5)
    def ai_chat(self):
        self.client.post(
            "/web/ai/chat/",
            data=json.dumps({"message": random.choice(AI_MESSAGES)}),
            headers={
                **self.csrf_headers(),
                "Content-Type": "application/json",
            },
            name="POST /web/ai/chat/",
        )

    @task(4)
    def like_post(self):
        if not self.post_ids:
            self.discover_ids()
        if self.post_ids:
            post_id = random.choice(self.post_ids)
            self.client.post(
                f"/questions/{post_id}/upvote/",
                headers=self.csrf_headers(),
                name="POST /questions/:id/upvote/",
            )

    @task(3)
    def comment_on_post(self):
        if not self.post_ids:
            self.discover_ids()
        if self.post_ids:
            post_id = random.choice(self.post_ids)
            self.client.post(
                f"/questions/{post_id}/",
                data={"content": f"[LOAD] Comment from {self.username} at {time.time():.0f}"},
                headers=self.csrf_headers(),
                name="POST /questions/:id/comment/",
            )

    @task(2)
    def repost_skillhub_post(self):
        if not self.post_ids:
            self.discover_ids()
        if self.post_ids:
            post_id = random.choice(self.post_ids)
            response = self.client.post(
                f"/questions/{post_id}/spread/",
                headers=self.csrf_headers(),
                name="POST /questions/:id/spread/",
            )
            try:
                new_id = response.json().get("question_id")
            except Exception:
                new_id = None
            if new_id:
                self.post_ids.append(int(new_id))

    @task(4)
    def send_message(self):
        if not self.message_partner_ids:
            self.discover_ids()
        if self.message_partner_ids:
            partner_id = random.choice(self.message_partner_ids)
            self.client.post(
                f"/messages/{partner_id}/send/",
                data={"content": f"[LOAD] Message from {self.username} at {time.time():.0f}"},
                headers=self.csrf_headers(),
                name="POST /messages/:id/send/",
            )

    @task(2)
    def poll_notifications_api(self):
        self.client.get("/api/notifications/badge/", name="GET /api/notifications/badge/")
