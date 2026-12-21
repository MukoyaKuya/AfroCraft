# Ujuzi.Space Performance Testing

What performance checks exist in the repo and how to run them.

---

## 1. Query Budgets (every CI run)

`sitewide/tests/test_performance_budgets.py` asserts that query counts stay flat as data grows. Covered views include the jobs list, document vault, marketplace list, workroom list, creator directory (default, filtered, search-heavy), creator detail, dashboard, Q&A list, SkillHub feed, client appointments and appointment detail.

```bash
python manage.py test sitewide.tests.test_performance_budgets --settings=config.settings.test
```

Add a budget test whenever you add a list view or a feed.

## 2. TTFB Benchmarks (CI job `ttfb-benchmark`)

`tools/run_ttfb_benchmarks.py` measures cold vs warm time-to-first-byte for cached directory/service pages and compares against `tools/benchmark_config.json` (`min_speedup`, `max_warm_ms` per scenario).

```bash
python tools/run_ttfb_benchmarks.py                     # all
python tools/run_ttfb_benchmarks.py --creator-directory
python tools/run_ttfb_benchmarks.py --agency-directory
python tools/run_ttfb_benchmarks.py --services-index
python tools/run_ttfb_benchmarks.py --update-baseline   # after intentional improvements
```

The underlying profilers are `tools/profile_directory_cache.py`, `tools/profile_agency_cache.py`, `tools/profile_services_cache.py` and `tools/profile_service_detail_cache.py`.

## 3. Load Testing (manual)

Locust scenario: `scripts/loadtest_locust.py` (`UjuziUser`) — logs in as seeded clients and exercises SkillHub, messaging, Q&A, notifications and AI chat, including WebSocket traffic when `websocket-client` is installed.

```bash
pip install -r requirements-loadtest.txt
DJANGO_SETTINGS_MODULE=config.settings.test python manage.py shell < scripts/seed_loadtest_data.py
# Run the app with LOAD_TEST_AI_MOCK=True so AI requests don't hit Gemini/Groq
locust -f scripts/loadtest_locust.py --host=http://localhost:8000
```

`LOAD_TEST_PASSWORD` and `LOAD_TEST_CLIENTS` tune the seeded accounts used by the scenario.

## 4. Browser Timing Checks

`e2e/tests/test_critical_journeys.py` includes simple timing tests for the creator directory and API responses, plus a query-count check.

## 5. Profiling

- **django-silk** — set `ENABLE_PROFILING=True` (local only); available at `/silk/` when `DEBUG` is on.
- **Sentry** — performance tracing via `SENTRY_TRACES_SAMPLE_RATE` (see [MONITORING.md](MONITORING.md)).

---

## Related Documentation

- [Testing Strategy](TESTING_STRATEGY.md)
- [Performance Tuning](PERFORMANCE_TUNING.md)
- [Monitoring & Observability](MONITORING.md)
