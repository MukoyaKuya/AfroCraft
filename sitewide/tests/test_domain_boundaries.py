from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


class DomainBoundaryRegressionTests(SimpleTestCase):
    domain_app_paths = {
        Path("admin_portal"),
        Path("ai_assistant"),
        Path("api"),
        Path("bookings"),
        Path("workrooms"),
        Path("community"),
        Path("content"),
        Path("documents"),
        Path("identity"),
        Path("integrations"),
        Path("jobs"),
        Path("marketplace"),
        Path("messaging"),
        Path("payments"),
        Path("profiles"),
        Path("retainers"),
        Path("security"),
        Path("services"),
        Path("users"),
    }
    ignored_parts = {
        ".git",
        ".mypy_cache",
        ".pytest_cache",
        "__pycache__",
        "scratch",
        "venv",
        ".venv",
    }

    def test_extracted_domains_do_not_depend_on_legacy_core_views(self):
        forbidden_patterns = [
            "core.views" + ".jobs",
            "core.views import " + "jobs",
            "from core.views.jobs",
            "core.views" + ".escrow",
            "core.views import " + "escrow",
            "from core.views.escrow",
            "core.views" + ".notifications",
            "core.views import " + "notifications",
            "from core.views.notifications",
            "core.views" + ".messaging",
            "core.views import " + "messaging",
            "from core.views.messaging",
            "core.views" + ".qa",
            "core.views import " + "qa",
            "from core.views.qa",
            "core.views" + ".appointments",
            "core.views import " + "appointments",
            "from core.views.appointments",
            "core.views" + ".retainer",
            "core.views import " + "retainer",
            "from core.views.retainer",
            "core.admin_views",
            "from core import admin_views",
            "import core.admin_views",
        ]
        allowed_paths = {
            Path("core/views/jobs.py"),
            Path("core/views/escrow.py"),
            Path("core/views/notifications.py"),
            Path("core/views/messaging.py"),
            Path("core/views/qa.py"),
            Path("core/views/appointments.py"),
            Path("core/views/retainer.py"),
            Path("sitewide/tests/test_domain_boundaries.py"),
        }
        offenders = []
        for path in Path(settings.BASE_DIR).rglob("*.py"):
            relative_path = path.relative_to(settings.BASE_DIR)
            if relative_path in allowed_paths:
                continue
            if self.ignored_parts.intersection(relative_path.parts):
                continue

            content = path.read_text(encoding="utf-8")
            for pattern in forbidden_patterns:
                if pattern in content:
                    offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Extracted route/view behavior belongs in the owning domain app. "
            "Add new jobs code to jobs.*, payment/escrow code to payments.*, "
            "notification code to community.*, messaging code to messaging.*, "
            "Q&A/SkillHub code to community.*, "
            "appointment/booking code to bookings.*, retainer code to retainers.*, "
            "and admin portal code to admin_portal.* instead.",
        )

    def test_domain_apps_do_not_import_core_view_layers(self):
        forbidden_patterns = [
            "core.views",
            "from core import admin_views",
            "core.admin_views",
            "import core.admin_views",
        ]
        offenders = []

        for app_path in self.domain_app_paths:
            root = Path(settings.BASE_DIR) / app_path
            if not root.exists():
                continue

            for path in root.rglob("*.py"):
                relative_path = path.relative_to(settings.BASE_DIR)
                if self.ignored_parts.intersection(relative_path.parts):
                    continue

                content = path.read_text(encoding="utf-8")
                for pattern in forbidden_patterns:
                    if pattern in content:
                        offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Domain apps should import domain services/views directly, not core view compatibility layers.",
        )

    def test_domain_apps_do_not_import_views_from_other_domain_apps(self):
        offenders = []
        domain_names = {app_path.name for app_path in self.domain_app_paths}

        for app_path in self.domain_app_paths:
            root = Path(settings.BASE_DIR) / app_path
            if not root.exists():
                continue

            for path in root.rglob("*.py"):
                relative_path = path.relative_to(settings.BASE_DIR)
                if self.ignored_parts.intersection(relative_path.parts):
                    continue
                if "tests" in relative_path.parts or path.name.startswith("test_"):
                    continue

                content = path.read_text(encoding="utf-8")
                for other_app in domain_names:
                    if other_app == app_path.name:
                        continue
                    patterns = [
                        f"from {other_app}.views",
                        f"import {other_app}.views",
                    ]
                    for pattern in patterns:
                        if pattern in content:
                            offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Domain apps should not import view modules from other domain apps. Use services or selectors instead.",
        )

    def test_management_commands_and_tasks_do_not_import_from_views(self):
        offenders = []

        for app_path in self.domain_app_paths:
            root = Path(settings.BASE_DIR) / app_path
            if not root.exists():
                continue

            for path in root.rglob("*.py"):
                relative_path = path.relative_to(settings.BASE_DIR)
                if self.ignored_parts.intersection(relative_path.parts):
                    continue
                if "tests" in relative_path.parts or path.name.startswith("test_"):
                    continue

                is_command = "management" in relative_path.parts and "commands" in relative_path.parts
                is_task = path.name == "tasks.py"
                if not (is_command or is_task):
                    continue

                content = path.read_text(encoding="utf-8")
                for domain_name in {a.name for a in self.domain_app_paths}:
                    patterns = [
                        f"from {domain_name}.views",
                        f"import {domain_name}.views",
                    ]
                    for pattern in patterns:
                        if pattern in content:
                            offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Management commands and Celery tasks should not import from view modules. Use domain services instead.",
        )

    def test_core_admin_is_compatibility_shim_only(self):
        core_admin_path = Path(settings.BASE_DIR) / "core" / "admin.py"
        if not core_admin_path.exists():
            return

        content = core_admin_path.read_text(encoding="utf-8")

        forbidden_patterns = [
            "@admin.register",
            "admin.site.register",
            "from core.models",
            "import core.models",
        ]
        offenders = [
            pattern
            for pattern in forbidden_patterns
            if pattern in content
        ]

        self.assertEqual(
            offenders,
            [],
            "core.admin must remain a compatibility shim; register domain models in owning app admin modules.",
        )

    def test_domain_models_are_registered_in_owning_admin_modules(self):
        from django.apps import apps
        from django.contrib import admin

        domain_app_labels = {
            app_path.name
            for app_path in self.domain_app_paths
            if apps.is_installed(app_path.name)
        }
        registered_models = admin.site._registry
        missing = []
        misplaced = []

        for app_label in sorted(domain_app_labels):
            app_config = apps.get_app_config(app_label)
            for model in app_config.get_models():
                if model._meta.abstract:
                    continue
                if model not in registered_models:
                    missing.append(f"{app_label}.{model.__name__}")
                    continue

                admin_module = registered_models[model].__class__.__module__
                if not admin_module.startswith(f"{app_label}."):
                    misplaced.append(f"{app_label}.{model.__name__} -> {admin_module}")

        self.assertEqual(missing, [], "Every domain model should be visible in its owning app admin.")
        self.assertEqual(misplaced, [], "Domain models should be registered by their owning app admin module.")

    def test_domain_apps_do_not_import_core_service_compatibility_layers(self):
        forbidden_patterns = [
            "core.services.ai_service",
            "core.services.gamification",
            "core.services.messaging",
            "core.services.notifications",
            "core.services.realtime",
            "core.services.search",
            "core.services.sms_service",
            "core.services.escrow",
            "core.services.skillhub_feed",
            "from core.services import",
            "core.mpesa",
            "from core import mpesa",
            "from core.mpesa import",
        ]
        offenders = []

        for app_path in self.domain_app_paths:
            root = Path(settings.BASE_DIR) / app_path
            if not root.exists():
                continue

            for path in root.rglob("*.py"):
                relative_path = path.relative_to(settings.BASE_DIR)
                if self.ignored_parts.intersection(relative_path.parts):
                    continue

                content = path.read_text(encoding="utf-8")
                for pattern in forbidden_patterns:
                    if pattern in content:
                        offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Domain apps must import AI, notification, realtime, search, feed, "
            "gamification, messaging, escrow, SMS, and provider behavior from owning "
            "domain modules, not core compatibility shims.",
        )

    def test_domain_apps_do_not_import_core_utility_compatibility_layers(self):
        forbidden_patterns = [
            "from core.utils.",
            "import core.utils",
            "core.utils.",
        ]
        offenders = []

        for app_path in self.domain_app_paths:
            root = Path(settings.BASE_DIR) / app_path
            if not root.exists():
                continue

            for path in root.rglob("*.py"):
                relative_path = path.relative_to(settings.BASE_DIR)
                if self.ignored_parts.intersection(relative_path.parts):
                    continue

                content = path.read_text(encoding="utf-8")
                for pattern in forbidden_patterns:
                    if pattern in content:
                        offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Domain apps must import utilities from owning modules such as "
            "accounts.email_verification, identity.background_checks, "
            "ai_assistant.security, common.*, security.spam_detector, "
            "not core.utils compatibility shims.",
        )

    def test_runtime_code_does_not_import_core_signal_or_task_shims(self):
        forbidden_patterns = [
            "core.signals",
            "from core.signals",
            "import core.signals",
            "core.tasks",
            "from core.tasks",
            "import core.tasks",
        ]
        allowed_paths = {
            Path("core/signals.py"),
            Path("core/tasks.py"),
            Path("sitewide/tests/test_domain_boundaries.py"),
        }
        offenders = []

        for path in Path(settings.BASE_DIR).rglob("*.py"):
            relative_path = path.relative_to(settings.BASE_DIR)
            if relative_path in allowed_paths:
                continue
            if self.ignored_parts.intersection(relative_path.parts):
                continue

            content = path.read_text(encoding="utf-8")
            for pattern in forbidden_patterns:
                if pattern in content:
                    offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Signal receivers and Celery tasks must be imported from owning apps, "
            "not from core.signals or core.tasks compatibility shims.",
        )

    def test_celery_configuration_uses_domain_task_names(self):
        from config.celery import app

        offenders = []
        for schedule_name, entry in app.conf.beat_schedule.items():
            task_name = entry.get("task", "")
            if task_name.startswith("core.tasks."):
                offenders.append(f"beat schedule {schedule_name}: {task_name}")

        for task_pattern in app.conf.task_routes:
            if str(task_pattern).startswith("core.tasks."):
                offenders.append(f"task route: {task_pattern}")

        self.assertEqual(
            offenders,
            [],
            "Celery beat schedules and routes must reference domain task modules, not core.tasks.",
        )

    def test_websocket_routing_uses_domain_owned_consumers(self):
        from config.routing import websocket_urlpatterns

        expected_modules = {
            "ChatConsumer": "messaging.consumers",
            "NotificationConsumer": "community.consumers",
            "SkillHubFeedConsumer": "community.consumers",
            "VideoConsultConsumer": "workrooms.consumers",
        }

        offenders = []
        routed_consumers = {
            route.callback.consumer_class.__name__: route.callback.consumer_class
            for route in websocket_urlpatterns
        }
        for consumer_name, module_name in expected_modules.items():
            routed_consumer = routed_consumers.get(consumer_name)
            if routed_consumer is None:
                offenders.append(f"missing websocket route for {consumer_name}")
            elif routed_consumer.__module__ != module_name:
                offenders.append(f"config.routing.{consumer_name} -> {routed_consumer.__module__}")

        self.assertEqual(
            offenders,
            [],
            "WebSocket consumers must be owned by domain apps and routed directly from config.routing.",
        )

    def test_pytest_uses_explicit_test_settings_module(self):
        pytest_ini = Path(settings.BASE_DIR) / "pytest.ini"
        content = pytest_ini.read_text(encoding="utf-8")

        self.assertIn("DJANGO_SETTINGS_MODULE = config.settings.test", content)
        self.assertNotIn("DJANGO_SETTINGS_MODULE = config.settings\n", content)

    def test_docker_env_example_matches_compose_database_contract(self):
        env_values = self._read_env_example(Path(".env.docker.example"))

        self.assertEqual(
            env_values.get("DATABASE_URL"),
            "postgres://ujuzi:ujuzi_pass@db:5432/ujuzi_db",
        )
        self.assertEqual(env_values.get("REDIS_URL"), "redis://redis:6379/0")

    def test_production_env_example_covers_startup_check_requirements(self):
        env_values = self._read_env_example(Path(".env.production.example"))
        required_keys = {
            "DJANGO_SETTINGS_MODULE",
            "DEBUG",
            "SECRET_KEY",
            "ALLOWED_HOSTS",
            "CSRF_TRUSTED_ORIGINS",
            "DATABASE_URL",
            "REDIS_URL",
            "CACHE_BACKEND",
            "CACHE_LOCATION",
            "SECURE_SSL_REDIRECT",
            "SESSION_COOKIE_SECURE",
            "CSRF_COOKIE_SECURE",
            "ACCOUNT_EMAIL_VERIFICATION",
            "GS_BUCKET_NAME",
            "GS_PUBLIC_MEDIA",
            "GS_QUERYSTRING_AUTH",
            "CLAMAV_HOST",
            "CLAMAV_PORT",
            "CLAMAV_FAIL_CLOSED",
            "MPESA_ENVIRONMENT",
            "MPESA_CONSUMER_KEY",
            "MPESA_CONSUMER_SECRET",
            "MPESA_SHORTCODE",
            "MPESA_PASSKEY",
            "MPESA_CALLBACK_URL",
            "PLATFORM_URL",
            "PLATFORM_EMAIL",
            "EMAIL_HOST_USER",
            "EMAIL_HOST_PASSWORD",
            "SENTRY_DSN",
            "SENTRY_TRACES_SAMPLE_RATE",
            "FRONTEND_ASSET_BUNDLE_READY",
            "ALLOW_EXTERNAL_FRONTEND_CDN",
        }

        missing = sorted(required_keys - set(env_values))

        self.assertEqual(missing, [])
        self.assertEqual(env_values["DJANGO_SETTINGS_MODULE"], "config.settings.prod")
        self.assertEqual(env_values["DEBUG"], "False")
        self.assertEqual(env_values["ACCOUNT_EMAIL_VERIFICATION"], "mandatory")
        self.assertEqual(env_values["MPESA_ENVIRONMENT"], "production")
        self.assertNotEqual(env_values["MPESA_SHORTCODE"], "174379")
        self.assertTrue(env_values["MPESA_CALLBACK_URL"].startswith("https://"))
        self.assertEqual(env_values["CLAMAV_FAIL_CLOSED"], "True")
        self.assertEqual(env_values["GS_PUBLIC_MEDIA"], "False")

    def _read_env_example(self, relative_path):
        path = Path(settings.BASE_DIR) / relative_path
        values = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            values[key.strip()] = value.strip()
        return values

    def test_domain_views_do_not_render_core_template_namespace(self):
        forbidden_templates = [
            "core/apply_job.html",
            "core/careers.html",
            "core/agency_detail.html",
            "core/agency_directory.html",
            "core/agency_list.html",
            "core/agency_request.html",
            "core/notifications.html",
            "core/report_user.html",
            "core/documents/detail.html",
            "core/documents/list.html",
            "core/documents/shared.html",
            "core/documents/upload.html",
        ]
        offenders = []

        for app_path in self.domain_app_paths:
            root = Path(settings.BASE_DIR) / app_path
            if not root.exists():
                continue

            for path in root.rglob("*.py"):
                relative_path = path.relative_to(settings.BASE_DIR)
                if self.ignored_parts.intersection(relative_path.parts):
                    continue

                content = path.read_text(encoding="utf-8")
                for template_name in forbidden_templates:
                    if template_name in content:
                        offenders.append(f"{relative_path}: renders {template_name!r}")

        self.assertEqual(
            offenders,
            [],
            "Domain views must render templates from their owning app namespace, "
            "not templates/core compatibility paths.",
        )

    def test_core_template_namespace_has_no_domain_templates(self):
        core_template_root = Path(settings.BASE_DIR) / "templates" / "core"
        if not core_template_root.exists():
            return

        offenders = [
            str(path.relative_to(settings.BASE_DIR))
            for path in core_template_root.rglob("*.html")
            if not self.ignored_parts.intersection(path.relative_to(settings.BASE_DIR).parts)
        ]

        self.assertEqual(
            offenders,
            [],
            "Domain templates should live under templates/<owning_app>/, not templates/core/.",
        )

    def test_domain_apps_do_not_import_core_form_compatibility_layer(self):
        forbidden_patterns = [
            "core.forms",
            "from core.forms import",
            "from core import forms",
        ]
        offenders = []

        for app_path in self.domain_app_paths:
            root = Path(settings.BASE_DIR) / app_path
            if not root.exists():
                continue

            for path in root.rglob("*.py"):
                relative_path = path.relative_to(settings.BASE_DIR)
                if self.ignored_parts.intersection(relative_path.parts):
                    continue

                content = path.read_text(encoding="utf-8")
                for pattern in forbidden_patterns:
                    if pattern in content:
                        offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Domain apps must import forms from owning apps, not core.forms.",
        )

    def test_domain_apps_do_not_import_core_validator_compatibility_layer(self):
        forbidden_patterns = [
            "from core.validators import",
            "import core.validators",
        ]
        offenders = []

        for app_path in self.domain_app_paths:
            root = Path(settings.BASE_DIR) / app_path
            if not root.exists():
                continue

            for path in root.rglob("*.py"):
                relative_path = path.relative_to(settings.BASE_DIR)
                if "migrations" in relative_path.parts:
                    continue
                if self.ignored_parts.intersection(relative_path.parts):
                    continue

                content = path.read_text(encoding="utf-8")
                for pattern in forbidden_patterns:
                    if pattern in content:
                        offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Domain apps must import validators from common.file_validators or owning app validators, not core.validators.",
        )

    def test_retainers_app_owns_retainer_model_imports(self):
        forbidden_patterns = [
            "from core.models import RetainerPlan",
            "from core.models import RetainerSubscription",
            "core.models.payments import RetainerPlan",
            "core.models.payments import RetainerSubscription",
        ]
        offenders = []
        root = Path(settings.BASE_DIR) / "retainers"

        for path in root.rglob("*.py"):
            relative_path = path.relative_to(settings.BASE_DIR)
            if self.ignored_parts.intersection(relative_path.parts):
                continue

            content = path.read_text(encoding="utf-8")
            for pattern in forbidden_patterns:
                if pattern in content:
                    offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Retainer model ownership has moved to retainers.models; "
            "retainers app code should not import these models through core compatibility paths.",
        )


    def test_documents_app_owns_document_model_imports(self):
        forbidden_patterns = [
            "from core.models import Document",
            "from core.models import DocumentReviewRequest",
            "core.models.workroom import Document",
            "core.models.workroom import DocumentReviewRequest",
        ]
        offenders = []
        root = Path(settings.BASE_DIR) / "documents"

        for path in root.rglob("*.py"):
            relative_path = path.relative_to(settings.BASE_DIR)
            if self.ignored_parts.intersection(relative_path.parts):
                continue

            content = path.read_text(encoding="utf-8")
            for pattern in forbidden_patterns:
                if pattern in content:
                    offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Document model ownership has moved to documents.models; "
            "documents app code should not import these models through core compatibility paths.",
        )

    def test_marketplace_app_owns_marketplace_model_imports(self):
        forbidden_patterns = [
            "from core.models import DocumentTemplate",
            "from core.models import TemplatePurchase",
            "core.models.content import DocumentTemplate",
            "core.models.payments import TemplatePurchase",
        ]
        offenders = []
        root = Path(settings.BASE_DIR) / "marketplace"

        for path in root.rglob("*.py"):
            relative_path = path.relative_to(settings.BASE_DIR)
            if self.ignored_parts.intersection(relative_path.parts):
                continue

            content = path.read_text(encoding="utf-8")
            for pattern in forbidden_patterns:
                if pattern in content:
                    offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Marketplace model ownership has moved to marketplace.models; "
            "marketplace app code should not import these models through core compatibility paths.",
        )

    def test_messaging_app_owns_message_model_imports(self):
        forbidden_patterns = [
            "from core.models import Message",
            "core.models.engagement import Message",
        ]
        offenders = []
        root = Path(settings.BASE_DIR) / "messaging"

        for path in root.rglob("*.py"):
            relative_path = path.relative_to(settings.BASE_DIR)
            if self.ignored_parts.intersection(relative_path.parts):
                continue

            content = path.read_text(encoding="utf-8")
            for pattern in forbidden_patterns:
                if pattern in content:
                    offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Message model ownership has moved to messaging.models; "
            "messaging app code should not import it through core compatibility paths.",
        )

    def test_community_app_owns_notification_model_imports(self):
        forbidden_patterns = [
            "from core.models import Notification",
            "core.models.engagement import Notification",
        ]
        offenders = []
        root = Path(settings.BASE_DIR) / "community"

        for path in root.rglob("*.py"):
            relative_path = path.relative_to(settings.BASE_DIR)
            if self.ignored_parts.intersection(relative_path.parts):
                continue

            content = path.read_text(encoding="utf-8")
            for pattern in forbidden_patterns:
                if pattern in content:
                    offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Notification model ownership has moved to community.models; "
            "community app code should not import it through core compatibility paths.",
        )

    def test_community_app_owns_qa_model_imports(self):
        forbidden_patterns = [
            "from core.models import Question",
            "from core.models import SavedQuestion",
            "from core.models import Answer",
            "core.models.content import Question",
            "core.models.content import SavedQuestion",
            "core.models.content import Answer",
        ]
        offenders = []
        root = Path(settings.BASE_DIR) / "community"

        for path in root.rglob("*.py"):
            relative_path = path.relative_to(settings.BASE_DIR)
            if self.ignored_parts.intersection(relative_path.parts):
                continue

            content = path.read_text(encoding="utf-8")
            for pattern in forbidden_patterns:
                if pattern in content:
                    offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Q&A model ownership has moved to community.models; "
            "community app code should not import these models through core compatibility paths.",
        )

    def test_workrooms_app_owns_workroom_model_imports(self):
        forbidden_patterns = [
            "from core.models import WorkRoom",
            "from core.models import WorkNote",
            "core.models.workroom import WorkRoom",
            "core.models.workroom import WorkNote",
        ]
        offenders = []
        root = Path(settings.BASE_DIR) / "workrooms"

        for path in root.rglob("*.py"):
            relative_path = path.relative_to(settings.BASE_DIR)
            if self.ignored_parts.intersection(relative_path.parts):
                continue

            content = path.read_text(encoding="utf-8")
            for pattern in forbidden_patterns:
                if pattern in content:
                    offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Case-room model ownership has moved to workrooms.models; "
            "workrooms app code should not import these models through core compatibility paths.",
        )

    def test_bookings_app_owns_appointment_model_imports(self):
        forbidden_patterns = [
            "from core.models import Appointment",
            "from core.models import AvailabilitySlot",
            "core.models.bookings import Appointment",
            "core.models.bookings import AvailabilitySlot",
        ]
        offenders = []
        root = Path(settings.BASE_DIR) / "bookings"

        for path in root.rglob("*.py"):
            relative_path = path.relative_to(settings.BASE_DIR)
            if self.ignored_parts.intersection(relative_path.parts):
                continue

            content = path.read_text(encoding="utf-8")
            for pattern in forbidden_patterns:
                if pattern in content:
                    offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Appointment model ownership has moved to bookings.models; "
            "bookings app code should not import these models through core compatibility paths.",
        )

    def test_jobs_app_owns_job_model_imports(self):
        forbidden_patterns = [
            "from core.models import Job",
            "from core.models import JobProposal",
            "from core.models import JobReview",
            "from core.models import JobMilestone",
            "from core.models import ExternalJob",
            "from core.models import PlatformJob",
            "from core.models import JobApplication",
            "core.models.jobs import Job",
            "core.models.jobs import JobProposal",
            "core.models.jobs import JobReview",
            "core.models.jobs import JobMilestone",
            "core.models.jobs import ExternalJob",
            "core.models.jobs import PlatformJob",
            "core.models.jobs import JobApplication",
        ]
        offenders = []
        root = Path(settings.BASE_DIR) / "jobs"

        for path in root.rglob("*.py"):
            relative_path = path.relative_to(settings.BASE_DIR)
            if self.ignored_parts.intersection(relative_path.parts):
                continue

            content = path.read_text(encoding="utf-8")
            for pattern in forbidden_patterns:
                if pattern in content:
                    offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Job model ownership has moved to jobs.models; "
            "jobs app code should not import these models through core compatibility paths.",
        )

    def test_payments_app_owns_payment_model_imports(self):
        forbidden_patterns = [
            "from core.models import Payment",
            "from core.models import Payout",
            "from core.models import Wallet",
            "from core.models import WalletTransaction",
            "core.models.payments import Payment",
            "core.models.payments import Payout",
            "core.models.payments import Wallet",
            "core.models.payments import WalletTransaction",
        ]
        offenders = []
        root = Path(settings.BASE_DIR) / "payments"

        for path in root.rglob("*.py"):
            relative_path = path.relative_to(settings.BASE_DIR)
            if self.ignored_parts.intersection(relative_path.parts):
                continue

            content = path.read_text(encoding="utf-8")
            for pattern in forbidden_patterns:
                if pattern in content:
                    offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Payment model ownership has moved to payments.models; "
            "payments app code should not import these models through core compatibility paths.",
        )

    def test_profiles_app_owns_profile_model_imports(self):
        forbidden_patterns = [
            "from core.models import County",
            "from core.models import Agency",
            "from core.models import AgencyImage",
            "from core.models import CreatorProfile",
            "from core.models import SavedCreator",
            "from core.models import ProfileView",
            "from core.models import ClientRecommendation",
            "from core.models import Sponsorship",
            "from core.models import Testimonial",
            "from core.models import Review",
            "core.models.agencies import County",
            "core.models.agencies import Agency",
            "core.models.agencies import AgencyImage",
            "core.models.agencies import CreatorProfile",
            "core.models.agencies import SavedCreator",
            "core.models.agencies import ProfileView",
            "core.models.agencies import ClientRecommendation",
            "core.models.agencies import Sponsorship",
            "core.models.agencies import Testimonial",
            "core.models.agencies import Review",
        ]
        allowed_paths = {
            Path("sitewide/tests/test_domain_boundaries.py"),
        }
        offenders = []
        for path in Path(settings.BASE_DIR).rglob("*.py"):
            relative_path = path.relative_to(settings.BASE_DIR)
            if relative_path in allowed_paths:
                continue
            if self.ignored_parts.intersection(relative_path.parts):
                continue
            if "legacy_tests_archive" in relative_path.parts:
                continue

            content = path.read_text(encoding="utf-8")
            for pattern in forbidden_patterns:
                if pattern in content:
                    offenders.append(f"{relative_path}: contains {pattern!r}")

        self.assertEqual(
            offenders,
            [],
            "Profile and agency model ownership has moved to profiles.models; "
            "new code should not import these models through core compatibility paths.",
        )
