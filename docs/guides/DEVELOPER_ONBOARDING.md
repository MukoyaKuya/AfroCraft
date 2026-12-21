# Ujuzi.Space Developer Onboarding Runbook

This guide helps a developer set up Ujuzi.Space, understand the Django app layout, and find the main workflows. Ujuzi.Space is a marketplace connecting clients with African creators and agencies/studios. Historical documents under `docs/archive/` and `docs/release/` may still describe the former legal-services product; see [Product Transition](../PRODUCT_TRANSITION.md).

## 1. Local setup

Use Python 3.14 (the version used by the Docker image and CI; the project targets Django 6.1). From the repository root:

```powershell
py -3.14 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

Review `.env` and set values for the services you intend to use. The example contains placeholders, not deployable credentials. Then run:

```powershell
python manage.py migrate --settings=config.settings.dev
python manage.py runserver --settings=config.settings.dev
```

Create a local administrator when needed:

```powershell
python manage.py createsuperuser --settings=config.settings.dev
```

The web app is served at `http://127.0.0.1:8000/`. The REST API is rooted at `/api/v1/`, with interactive docs at `/api/v1/docs/`.

### Optional services

- PostgreSQL can be configured with `DATABASE_URL`; SQLite is suitable for basic local work and the test settings default to SQLite unless configured otherwise.
- Redis enables shared cache and Channels functionality. Some background work also uses Celery.
- M-Pesa, email, AI, cloud storage, and external identity integrations require their own environment values. Use mocks or local development settings where available; do not use production credentials locally.
- Docker Compose configuration and environment examples are in the repository root.

## 2. Application map

| Area | Apps | Responsibility |
|---|---|---|
| Accounts and identity | `users`, `accounts`, `identity` | User model (roles CLIENT, CREATOR, AGENCY_ADMIN), authentication, onboarding, and verification (`identity` is a helper package, not an installed app) |
| Creator marketplace | `profiles`, `services`, `marketplace`, `content` | Creator profiles, agencies, services, listings, and published content |
| Engagements and payments | `bookings`, `jobs`, `payments`, `retainers` | Bookings, proposals, payment records, escrow, and subscriptions |
| Community and communication | `community`, `messaging`, `workrooms` | SkillHub feed, Q&A, notifications, direct messages, and client-creator WorkRooms |
| Tools | `documents`, `ai_assistant` | Document vault, AI contract/brief review, and the project-scoping AI assistant |
| Platform services | `admin_portal`, `security`, `sitewide`, `common`, `api` | Admin operations, cross-cutting security, shared helpers, and API |

`config/` contains settings, URL routing, ASGI/WSGI setup, and background-task configuration. `templates/` and `static/` contain the web interface. Web routes are assembled in `config/urls.py`; API routers live under `api/routers/`.

Prefer domain services and selectors when one app needs another app’s behavior. Avoid importing another app’s view layer. The boundary checks in `sitewide/tests/test_domain_boundaries.py` document and enforce this direction.

## 3. Configuration and settings

`manage.py` refuses to run without an explicit settings module: set `DJANGO_SETTINGS_MODULE=config.settings.dev` (PowerShell: `$env:DJANGO_SETTINGS_MODULE='config.settings.dev'`) or pass `--settings=...`; only `config.settings.dev`, `.test`, and `.prod` are accepted. (Outside `manage.py`, `DJANGO_SETTINGS_MODULE=config.settings` plus `UJUZI_SETTINGS=dev|test|prod` is still supported for older scripts.)

- `config.settings.dev` is for local development.
- `config.settings.test` is used by pytest and Django tests.
- `config.settings.prod` applies production requirements and hardening.

See [Environment Configuration](../ENVIRONMENT_CONFIGURATION.md) and [Configuration Reference](../CONFIGURATION_REFERENCE.md) for variable details. Production settings require explicit operational configuration; do not assume a local `.env` is suitable for deployment.

## 4. Tests and quality checks

Run the suite with:

```powershell
python -m pytest
```

Run the configured project quality gate with:

```powershell
python tools/run_quality_gate.py
```

For a focused change, run the relevant app tests first. Django commands can select test settings explicitly, for example:

```powershell
python manage.py check --settings=config.settings.test
```

Review `pytest.ini`, `pyproject.toml`, and `tools/run_quality_gate.py` for the current check configuration.

## 5. Sensitive workflows

Changes to payments, bookings, identity checks, document handling, or permissions need careful review. Follow the existing domain services, authorization checks, and audit logging patterns. Before changing an integration, inspect its current implementation and configuration rather than relying on older planning or audit documents.

## 6. Deployment references

Deployment instructions live in [Deployment Guide](../DEPLOYMENT_GUIDE.md), [VPS Deployment](../VPS_DEPLOYMENT.md), and [Cloud Run Setup](../deployment/CLOUD_RUN_SETUP.md). Dated records under `docs/release/` and `docs/archive/` describe specific past rehearsals and should not be treated as current deployment state.

## 7. Working conventions

- Follow the lint and formatting configuration in `pyproject.toml`.
- Keep secrets, real customer data, and production dumps out of commits.
- Regenerate `requirements.lock` after intentional dependency changes, using the procedure in the root README.
- Update relevant documentation when user-visible behavior or setup steps change.
