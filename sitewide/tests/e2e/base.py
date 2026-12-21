"""
Base test case for End-to-End (E2E) browser testing using Playwright.
"""

import os

os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"
import asyncio
import logging
import sys

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.servers.basehttp import WSGIServer
from django.test.testcases import LiveServerThread
from django.urls import reverse
from playwright.sync_api import sync_playwright

logger = logging.getLogger(__name__)


class _SerialWSGIServer(WSGIServer):
    """Non-threaded live server: handles one request at a time.

    With the in-memory SQLite test database, Django's default threaded live
    server shares a single connection across request threads. A browser fires
    concurrent background requests (status polling, WebSocket attempts), and
    overlapping queries on that shared connection raise
    ``sqlite3.InterfaceError``, making tests flaky. Serving requests serially
    avoids that; Django sends ``Connection: close`` for non-threaded servers,
    so keep-alive connections cannot block the queue.
    """

    def __init__(self, *args, connections_override=None, **kwargs):
        # LiveServerThread.run() already installs the overridden connections
        # in the server thread, which is where every request now runs.
        super().__init__(*args, **kwargs)


class _SerialLiveServerThread(LiveServerThread):
    server_class = _SerialWSGIServer


class PlaywrightTestCase(StaticLiveServerTestCase):
    """
    Base test case for End-to-End (E2E) browser testing using Playwright.
    Manages browser launch, context isolation, viewport sizing, and clean teardown.
    """
    server_thread_class = _SerialLiveServerThread

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if sys.platform == 'win32':
            try:
                asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
                loop = asyncio.ProactorEventLoop()
                asyncio.set_event_loop(loop)
            except Exception as e:
                logger.warning(f"Could not configure Windows ProactorEventLoop: {e}")
        cls.playwright = sync_playwright().start()
        headed = os.getenv('PLAYWRIGHT_HEADED', '0') == '1'
        try:
            cls.browser = cls.playwright.chromium.launch(headless=not headed)
        except Exception as e:
            logger.error(f"Failed to launch Playwright Chromium: {e}")
            cls.browser = None

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, 'browser') and cls.browser:
            cls.browser.close()
        if hasattr(cls, 'playwright') and cls.playwright:
            cls.playwright.stop()
        if sys.platform == 'win32':
            try:
                loop = asyncio.get_event_loop()
                if loop and not loop.is_closed():
                    loop.close()
            except Exception:
                pass
        super().tearDownClass()

    def setUp(self):
        super().setUp()
        if not getattr(self, 'browser', None):
            self.skipTest("Playwright Chromium browser is not available.")
        self.context = self.browser.new_context(viewport={'width': 1280, 'height': 800})
        self.page = self.context.new_page()

    def tearDown(self):
        if hasattr(self, 'context') and self.context:
            self.context.close()
        super().tearDown()

    def submit_and_wait(self, selector):
        """Click a form-submitting element and wait for the resulting page load.

        ``wait_for_load_state`` alone returns immediately while the *current*
        page is still idle, so assertions could read the pre-submit page.
        """
        with self.page.expect_navigation():
            self.page.click(selector)
        self.page.wait_for_load_state('networkidle')

    def login_client(self, username, password):
        """Helper to log in a client via the client login portal."""
        login_url = f"{self.live_server_url}{reverse('client_login')}"
        self.page.goto(login_url)
        self.page.fill('input[name="username"]', username)
        self.page.fill('input[name="password"]', password)
        self.submit_and_wait('form:has(input[name="password"]) button[type="submit"]')

    def login_creator(self, username, password):
        """Helper to log in a creator via the creator login portal."""
        login_url = f"{self.live_server_url}{reverse('creator_login')}"
        self.page.goto(login_url)
        self.page.fill('input[name="username"]', username)
        self.page.fill('input[name="password"]', password)
        self.submit_and_wait('form:has(input[name="password"]) button[type="submit"]')

    def logout_user(self):
        """Helper to log out the current user."""
        logout_url = f"{self.live_server_url}{reverse('logout')}"
        self.page.goto(logout_url)
        self.page.wait_for_load_state('networkidle')
