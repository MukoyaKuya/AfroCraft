/**
 * Ujuzi.Space Service Worker
 * Provides offline support, caching, and PWA functionality
 *
 * Strategy: Network-first with cache fallback
 * - Always try to fetch fresh content from the network
 * - Fall back to cache if network fails
 * - Cache essential assets for offline access
 */

const CACHE_NAME = "ujuzi-space-v1";
const CASE_CACHE_NAME = "ujuzi-space-workroom-snapshots-v1";
const OFFLINE_URL = "/offline/";

// Assets to pre-cache on install (keep minimal for fast install)
const PRECACHE_ASSETS = ["/", "/offline/", "/static/images/ujuzi-space-logo.svg"];

// URL patterns to cache dynamically (on first visit)
const CACHEABLE_PATTERNS = [
  /^\/static\/.*/, // All static files
  /^\/creators\/?$/, // Creator directory
  /^\/jobs\/?$/, // Jobs listing
  /^\/questions\/?$/, // Q&A listing
];

// Sensitive workroom data is cached separately and cleared on logout.
const CASE_SNAPSHOT_PATTERN = /^\/workrooms\/\d+\/offline-snapshot\.json$/;

// URL patterns to NEVER cache (always network-only)
const NEVER_CACHE_PATTERNS = [
  /^\/api\/.*/, // API calls
  /^\/admin\/.*/, // Admin panel
  /^\/portal\/.*/, // Admin portal
  /\/send\/?$/, // Message sending
  /\/submit\/?$/, // Form submissions
  /\/login\/?$/, // Auth pages
  /\/register\/?$/, // Registration
  /\/logout\/?$/, // Logout
  /\/checkout\/?$/, // Payment
  /\/callback\/?$/, // Payment callbacks
];

/**
 * Install Event - Pre-cache essential assets
 */
self.addEventListener("install", (event) => {
  console.log("[ServiceWorker] Installing...");

  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => {
        console.log("[ServiceWorker] Pre-caching assets");
        return cache.addAll(PRECACHE_ASSETS);
      })
      .then(() => {
        // Skip waiting to activate immediately
        return self.skipWaiting();
      })
      .catch((error) => {
        console.error("[ServiceWorker] Pre-cache failed:", error);
      })
  );
});

/**
 * Activate Event - Clean up old caches
 */
self.addEventListener("activate", (event) => {
  console.log("[ServiceWorker] Activating...");

  event.waitUntil(
    caches
      .keys()
      .then((cacheNames) => {
        return Promise.all(
          cacheNames
            .filter(
              (cacheName) =>
                cacheName !== CACHE_NAME && cacheName !== CASE_CACHE_NAME
            )
            .map((cacheName) => {
              console.log("[ServiceWorker] Deleting old cache:", cacheName);
              return caches.delete(cacheName);
            })
        );
      })
      .then(() => {
        // Take control of all clients immediately
        return self.clients.claim();
      })
  );
});

/**
 * Fetch Event - Network-first strategy with cache fallback
 */
self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);

  // Only handle same-origin requests
  if (url.origin !== location.origin) {
    return;
  }

  // Skip non-GET requests (POST, PUT, DELETE, etc.)
  if (request.method !== "GET") {
    return;
  }

  if (/^\/logout\/?$/.test(url.pathname)) {
    event.waitUntil(caches.delete(CASE_CACHE_NAME));
    return;
  }

  // Skip requests that should never be cached
  if (NEVER_CACHE_PATTERNS.some((pattern) => pattern.test(url.pathname))) {
    return;
  }

  if (CASE_SNAPSHOT_PATTERN.test(url.pathname)) {
    event.respondWith(
      fetch(request)
        .then((response) => {
          if (response.ok) {
            const responseClone = response.clone();
            caches.open(CASE_CACHE_NAME).then((cache) => {
              cache.put(request, responseClone);
            });
          }
          return response;
        })
        .catch(() => caches.match(request))
    );
    return;
  }

  // Handle navigation requests (HTML pages)
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request)
        .then((response) => {
          // Cache successful page loads
          if (response.ok) {
            const responseClone = response.clone();
            caches.open(CACHE_NAME).then((cache) => {
              cache.put(request, responseClone);
            });
          }
          return response;
        })
        .catch(() => {
          // Network failed - try cache, then offline page
          return caches.match(request).then((cachedResponse) => {
            return cachedResponse || caches.match(OFFLINE_URL);
          });
        })
    );
    return;
  }

  // Handle static assets and other GET requests
  if (CACHEABLE_PATTERNS.some((pattern) => pattern.test(url.pathname))) {
    event.respondWith(
      fetch(request)
        .then((response) => {
          // Cache successful responses
          if (response.ok) {
            const responseClone = response.clone();
            caches.open(CACHE_NAME).then((cache) => {
              cache.put(request, responseClone);
            });
          }
          return response;
        })
        .catch(() => {
          // Network failed - try cache
          return caches.match(request);
        })
    );
    return;
  }
});

/**
 * Message Event - Handle messages from the main thread
 */
self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") {
    self.skipWaiting();
  }

  if (event.data && event.data.type === "CLEAR_CACHE") {
    Promise.all([caches.delete(CACHE_NAME), caches.delete(CASE_CACHE_NAME)]).then(() => {
      console.log("[ServiceWorker] Cache cleared");
    });
  }
});

/**
 * Push Event - Handle push notifications (for future use)
 */
self.addEventListener("push", (event) => {
  if (!event.data) return;

  const data = event.data.json();
  const options = {
    body: data.body || "You have a new notification",
    icon: "/static/images/icons/icon-192x192.png",
    badge: "/static/images/icons/icon-72x72.png",
    vibrate: [100, 50, 100],
    data: {
      url: data.url || "/",
    },
    actions: data.actions || [],
  };

  event.waitUntil(
    self.registration.showNotification(data.title || "Ujuzi.Space", options)
  );
});

/**
 * Notification Click Event - Handle notification interactions
 */
self.addEventListener("notificationclick", (event) => {
  event.notification.close();

  const url = event.notification.data?.url || "/";

  event.waitUntil(
    clients
      .matchAll({ type: "window", includeUncontrolled: true })
      .then((clientList) => {
        // If a window is already open, focus it
        for (const client of clientList) {
          if (client.url === url && "focus" in client) {
            return client.focus();
          }
        }
        // Otherwise, open a new window
        if (clients.openWindow) {
          return clients.openWindow(url);
        }
      })
  );
});

console.log("[ServiceWorker] Script loaded");
