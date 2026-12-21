# Ujuzi.Space Testing Strategy

How the test suite is organised and how it is run locally and in CI.

---

## Layers

| Layer | Where | Runner |
|-------|-------|--------|
| Unit / model / service tests | `<app>/tests/` in every local app | `manage.py test` or `pytest` |
| View, routing and permission tests | `<app>/tests/`, `sitewide/tests/` | `manage.py test` |
| API tests (Django Ninja, `/api/v1/`) | `api/tests/` | `manage.py test` |
| Browser E2E journeys | `e2e/tests/test_critical_journeys.py` (Selenium, headless Chrome) | `manage.py test e2e.tests.test_critical_journeys` |
| Load tests | `scripts/loadtest_locust.py` | Locust (see [PERFORMANCE_TESTING.md](PERFORMANCE_TESTING.md)) |

Test apps are listed in `pytest.ini` (`testpaths`): `accounts admin_portal ai_assistant api bookings workrooms community content documents identity integrations jobs marketplace messaging payments profiles retainers security services sitewide users`.

---

## Test Infrastructure

- **pytest + pytest-django** — `pytest.ini` sets `DJANGO_SETTINGS_MODULE = config.settings.test` and `--reuse-db -x --tb=short`.
- **Django test runner** — most suites are `TestCase`-based and also run via `manage.py test --settings=config.settings.test`.
- **factory_boy** — shared factories in `tests/factories.py`: `UserFactory`, `ClientUserFactory`, `CreatorUserFactory`, `AdminUserFactory`, `CreatorProfileFactory`, `AgencyFactory`, `PayoutFactory`, `RetainerPlanFactory`, `RetainerSubscriptionFactory`, `UserReportFactory`.
- **Selenium** — browser E2E (`e2e/`).
- **coverage.py** — configured in `pyproject.toml` (`[tool.coverage.*]`).

### Shared fixtures (`conftest.py`)

```python
@pytest.fixture
def creator_user(db):
    User = get_user_model()
    return User.objects.create_user(
        username="test_creator",
        email="creator@example.com",
        password="StrongPass123!",
        role=User.Role.CREATOR,
        is_email_verified=True,
    )

@pytest.fixture
def creator_profile(creator_user):
    from profiles.models import CreatorProfile
    return CreatorProfile.objects.create(
        user=creator_user,
        city=CreatorProfile.County.NAIROBI,
        skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
        is_verified=True,
    )
```

Also available: `client_user` (role `CLIENT`) and `admin_user` (superuser).

### Example

```python
# retainers/tests/test_retainers.py style (pytest + factories)
from tests.factories import RetainerSubscriptionFactory

def test_subscription_belongs_to_client(db):
    sub = RetainerSubscriptionFactory()
    assert sub.plan.creator.user.is_creator
    assert sub.client.role == "CLIENT"
```

---

## Running Tests

```bash
# Whole suite (pytest)
pytest

# Single app / module
pytest bookings
python manage.py test workrooms.tests.test_workrooms --settings=config.settings.test

# Coverage
coverage run -m pytest
coverage report        # fails below fail_under in pyproject.toml

# Browser journeys (needs Chrome + chromedriver)
python manage.py test e2e.tests.test_critical_journeys --settings=config.settings.test
```

---

## Quality Gate

`tools/run_quality_gate.py` is the single entry point used locally and in CI (`.github/workflows/ci.yml`, Python 3.14). It runs, in order:

1. `tools/check_repo_hygiene.py` and secret scanning
2. `ruff check .` and `mypy api common`
3. `manage.py check` (test and dev settings) and `makemigrations --check --dry-run`
4. `manage.py release_audit` (URL snapshot)
5. Under coverage:
   - core audit tests: `sitewide.tests.test_routes`, `test_domain_boundaries`, `test_production_security_config`, `test_virus_scanner`, `test_smoke`, `test_seed_canonical_data`, `test_idempotency`, `test_operational_tools`
   - payment tests: `payments.tests.test_appointment_payment_lifecycle`, `payments.tests.test_mpesa_callback_reconciliation`
   - API smoke tests in `api.tests.test_api`
   - pytest suites: `security/tests/test_protected_media.py`, `security/tests/test_user_reports.py`, `retainers/tests/test_retainers.py`
6. A focused 80% coverage threshold for `retainers`/`security`.

`--only-slow-api` runs the full `api.tests` module (scheduled / manual CI runs only). The gate sets safe defaults for env vars such as `MPESA_MOCK_ENABLED=True` and `CLAMAV_FAIL_CLOSED=False`.

```bash
python tools/run_quality_gate.py
python tools/run_quality_gate.py --only-slow-api
```

---

## Coverage Policy

- Full-suite floor: `fail_under` in `pyproject.toml` (a ratchet — raise it as coverage improves, never lower it). Money paths (payments, escrow, payouts) should be held well above the floor.
- Retainers/security: 80% enforced by the quality gate.

See [TEST_COVERAGE.md](TEST_COVERAGE.md) for the per-area breakdown.

---

## What to Test When Changing Code

- **Models / migrations** — model methods and any data migration (e.g. legacy value mapping to `OTHER`).
- **Views** — role checks (`user.is_creator`, `user.is_agency_admin`, client-only views), object ownership, and redirects.
- **Payments** — M-Pesa callback idempotency and reconciliation.
- **Routes** — `sitewide.tests.test_routes` pins representative route names and the app each route resolves to; update it when routes change.

---

## Related Documentation

- [Test Coverage Report](TEST_COVERAGE.md)
- [Performance Testing](PERFORMANCE_TESTING.md)
- [CI/CD Pipeline](CI_CD.md)
