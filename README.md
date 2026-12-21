# Ujuzi.Space

**Discover African digital talent. Find the right creator for your next project.**

Ujuzi.Space is a Django-powered marketplace that helps clients discover creators and digital professionals across Africa. Creators can build a professional presence and offer services; clients can browse talent, connect, and commission work. The platform also includes community, messaging, booking, payments, and creator resources.

## Product features

- **Creator directory:** Search and browse creator profiles, skills, and services.
- **Professional profiles:** Creator portfolios, agency affiliations, testimonials, and reputation features.
- **Services marketplace:** Explore professional services and digital products.
- **Bookings and work requests:** Coordinate consultations and project engagements.
- **Messaging and community:** Communicate and participate in community discussions.
- **Payments:** Payment history and M-Pesa integrations support platform transactions.
- **Creator resources:** Articles, an AI project-scoping assistant, and a document vault.
- **Operations and trust:** Admin workflows, identity checks, moderation, and audit logging.

## Technology

- Python 3.14 and Django 6.1
- Django Ninja REST API under `/api/v1/`
- Daphne and Django Channels for ASGI and real-time features
- PostgreSQL in deployed environments; SQLite is available for local development and tests
- Redis for shared caching, channels, and background work where configured
- Tailwind CSS, HTMX, and Alpine.js in the server-rendered web interface
- M-Pesa integration, with external AI and cloud storage configured through environment variables

## Repository layout

| Path | Purpose |
|---|---|
| `config/` | Django settings, URL routing, ASGI/WSGI, and Celery configuration |
| `users/`, `accounts/`, `identity/` | User model, authentication, onboarding, and verification |
| `profiles/`, `services/`, `marketplace/` | Creator profiles, professional services, and marketplace listings |
| `bookings/`, `jobs/`, `payments/`, `retainers/` | Engagement and transaction workflows |
| `messaging/`, `community/`, `workrooms/` | Messaging, SkillHub community feed, and client–creator workrooms |
| `documents/`, `ai_assistant/` | Document vault and AI project assistant |
| `admin_portal/`, `security/`, `sitewide/`, `common/` | Administration and platform-wide functionality |
| `templates/`, `static/` | Django templates and frontend assets |
| `docs/` | Developer, architecture, operations, and security documentation |

## Local setup

### Requirements

- Python 3.14
- Git and pip
- PostgreSQL and Redis are optional for basic local development; some integrations require their corresponding services or credentials.

### Install and run

```powershell
py -3.14 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

Edit `.env` for your local setup. The checked-in example uses placeholders; never put production credentials in source control. Then initialize and start the app:

```powershell
python manage.py migrate --settings=config.settings.dev
python manage.py createsuperuser --settings=config.settings.dev
python manage.py runserver --settings=config.settings.dev
```

Open `http://127.0.0.1:8000/`. API routes are under `/api/v1/`; API documentation is available at `/api/v1/docs/`.

For Docker-based development, see [docker-compose.yml](docker-compose.yml) and the environment examples. For detailed environment requirements, see [Environment Configuration](docs/ENVIRONMENT_CONFIGURATION.md).

## Checks and tests

The repository includes a quality-gate script and pytest configuration. To run the project’s configured quality gate:

```powershell
python tools/run_quality_gate.py
```

To run the test suite directly:

```powershell
python -m pytest
```

Use `config.settings.test` for Django test commands. The complete local setup and architecture are described in the [Developer Onboarding Runbook](docs/guides/DEVELOPER_ONBOARDING.md).

## Documentation

Start at the [documentation index](docs/README.md). It links to architecture, API, setup, deployment, testing, and security materials. Some older reports document the platform’s earlier legal-services incarnation under the WakiliPlus and WakiliHub names; check their status and context before applying them to the current creator marketplace.

## Contributing

Use a focused branch, follow the conventions in `pyproject.toml`, and run the relevant checks before submitting changes. Keep secrets and real user data out of commits. See the onboarding runbook and CI documentation for the project workflow.

## License

See [LICENSE](LICENSE) for the project’s terms.
