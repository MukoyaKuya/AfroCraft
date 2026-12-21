import json
from pathlib import Path
from types import SimpleNamespace

from django.apps import apps
from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand, CommandError
from django.template.loader import render_to_string
from django.test import RequestFactory
from django.urls import NoReverseMatch, URLPattern, URLResolver, get_resolver, reverse
from django.utils import timezone

MOVED_APP_LABELS = (
    "users",
    "ai_assistant",
    "bookings",
    "workrooms",
    "community",
    "content",
    "documents",
    "jobs",
    "marketplace",
    "messaging",
    "payments",
    "profiles",
    "retainers",
    "security",
    "services",
)

CRITICAL_ROUTE_SAMPLES = {
    "home": (),
    "services": (),
    "service_detail": ("brand-identity",),
    "creators_directory": (),
    "creator_detail": (1,),
    "agencies_list": (),
    "agency_detail": (1,),
    "client_login": (),
    "creator_login": (),
    "dashboard": (),
    "book_creator": (1,),
    "payment_callback": (),
    "sponsorship_callback": (),
    "questions_list": (),
    "notifications": (),
    "jobs_list": (),
    "apply_job": (1,),
    "payment_history": (),
    "job_milestones": (1,),
    "template_list": (),
    "document_list": (),
    "document_detail": (1,),
    "document_shared": ("release-token",),
    "workroom_list": (),
    "inbox": (),
    "health_check": (),
    "readiness_check": (),
    "api-v1:openapi-json": (),
}

MOVED_TEMPLATE_NAMES = (
    "community/notifications.html",
    "documents/list.html",
    "documents/detail.html",
    "documents/shared.html",
    "documents/upload.html",
    "jobs/careers.html",
    "jobs/apply_job.html",
    "profiles/agencies/list.html",
    "profiles/agencies/directory.html",
    "profiles/agencies/detail.html",
    "profiles/agencies/request.html",
    "security/report_user.html",
    "services/index.html",
    "services/detail.html",
    "services/manage.html",
)


class DummyList(list):
    def count(self):
        return len(self)


class DummyObject(SimpleNamespace):
    def __getattr__(self, name):
        return ""

    def __str__(self):
        return str(getattr(self, "name", getattr(self, "title", "dummy")))

    def get_absolute_url(self):
        return "#"

    def get_category_display(self):
        return getattr(self, "category", "General")

    def get_job_type_display(self):
        return getattr(self, "job_type", "Full Time")

    def get_skill_category_display(self):
        return getattr(self, "skill_category", "General Practice")

    def get_service_type_display(self):
        return getattr(self, "service_type", "Creative Service")


class DummyForm(DummyObject):
    errors = {}

    def __len__(self):
        return 0

    def __iter__(self):
        return iter(())

    def as_p(self):
        return ""


def dummy_object(**kwargs):
    defaults = {
        "id": 1,
        "pk": 1,
        "title": "Release Audit Object",
        "name": "Release Audit Object",
        "description": "Release audit placeholder.",
        "created_at": timezone.now(),
        "updated_at": timezone.now(),
        "is_read": False,
        "is_verified": True,
        "is_featured": False,
        "slug": "release-audit",
        "url": "#",
        "location": "Nairobi",
        "city": "Nairobi",
        "category": "General",
        "skill_category": "General Practice",
        "service_type": "Creative Service",
        "price": 1000,
        "amount": 1000,
    }
    defaults.update(kwargs)
    return DummyObject(**defaults)


def render_context():
    document = dummy_object(title="Release Audit Document", category="Contract")
    agency = dummy_object(name="Release Audit LLP", description="Release audit agency.")
    job = dummy_object(title="Release Audit Job", company="Ujuzi.Space")
    service = dummy_object(title="Release Audit Service", slug="brand-identity")
    request_form = DummyForm()

    return {
        "notifications": DummyList(),
        "documents": DummyList([document]),
        "doc": document,
        "document": document,
        "shared_document": document,
        "share_token": "release-token",
        "categories": [("CONTRACT", "Contract")],
        "current_cat": "",
        "current_cat_label": "All",
        "search_query": "",
        "total_documents": 1,
        "filtered_count": 1,
        "ai_processed_count": 0,
        "shared_count": 0,
        "external_jobs": DummyList(),
        "internal_jobs": DummyList([job]),
        "has_external": False,
        "has_internal": True,
        "job": job,
        "form": request_form,
        "agency": agency,
        "agencies": DummyList([agency]),
        "team": DummyList(),
        "skill_categories_list": ["Family Law", "Commercial Law"],
        "agencies": DummyList([agency]),
        "reported_user": dummy_object(username="reported-user"),
        "services": DummyList([service]),
        "service": service,
        "creator_services": DummyList(),
        "assignments": DummyList(),
        "onboarding_requests": DummyList(),
    }


def iter_url_patterns(patterns, prefix="", namespace=""):
    for entry in patterns:
        pattern = f"{prefix}{entry.pattern}"
        if isinstance(entry, URLPattern):
            callback = entry.callback
            yield {
                "name": f"{namespace}:{entry.name}" if namespace and entry.name else entry.name,
                "pattern": pattern,
                "callback": f"{callback.__module__}.{getattr(callback, '__name__', callback.__class__.__name__)}",
            }
        elif isinstance(entry, URLResolver):
            child_namespace = namespace
            if entry.namespace:
                child_namespace = f"{namespace}:{entry.namespace}" if namespace else entry.namespace
            yield from iter_url_patterns(entry.url_patterns, pattern, child_namespace)


class Command(BaseCommand):
    help = "Run release audit checks for migrated domains, routes, and moved templates."

    def add_arguments(self, parser):
        parser.add_argument(
            "--snapshot-path",
            default="docs/release/url_snapshot.json",
            help="Path where the URL snapshot JSON should be written.",
        )
        parser.add_argument(
            "--skip-template-smoke",
            action="store_true",
            help="Skip moved-template render smoke checks.",
        )

    def handle(self, *args, **options):
        failures = []

        failures.extend(self._validate_contenttypes())
        failures.extend(self._validate_routes())
        self._write_url_snapshot(options["snapshot_path"])

        if not options["skip_template_smoke"]:
            failures.extend(self._smoke_templates())

        if failures:
            for failure in failures:
                self.stderr.write(self.style.ERROR(f"FAIL: {failure}"))
            raise CommandError(f"Release audit failed with {len(failures)} issue(s).")

        self.stdout.write(self.style.SUCCESS("Release audit passed."))

    def _validate_contenttypes(self):
        failures = []
        moved_models = []
        for app_label in MOVED_APP_LABELS:
            app_config = apps.get_app_config(app_label)
            for model in app_config.get_models():
                if model._meta.proxy or model._meta.auto_created:
                    continue
                moved_models.append(model)

        expected = {
            (model._meta.app_label, model._meta.model_name)
            for model in moved_models
        }
        existing = set(
            ContentType.objects
            .filter(app_label__in=MOVED_APP_LABELS)
            .values_list("app_label", "model")
        )

        for app_label, model_name in sorted(expected - existing):
            failures.append(f"Missing contenttype {app_label}.{model_name}")

        moved_model_names = {model_name for _, model_name in expected}
        stale_core = list(
            ContentType.objects
            .filter(app_label="core", model__in=moved_model_names)
            .order_by("model")
            .values_list("app_label", "model")
        )
        for app_label, model_name in stale_core:
            failures.append(f"Stale core contenttype remains for moved model {app_label}.{model_name}")

        self.stdout.write(f"Contenttypes checked: {len(expected)} moved model(s).")
        return failures

    def _validate_routes(self):
        failures = []
        for route_name, args in CRITICAL_ROUTE_SAMPLES.items():
            try:
                reverse(route_name, args=args)
            except NoReverseMatch as exc:
                failures.append(f"Route {route_name!r} did not reverse with args={args!r}: {exc}")
        self.stdout.write(f"Critical routes checked: {len(CRITICAL_ROUTE_SAMPLES)}.")
        return failures

    def _write_url_snapshot(self, snapshot_path):
        resolver = get_resolver()
        entries = sorted(
            (entry for entry in iter_url_patterns(resolver.url_patterns) if entry["name"]),
            key=lambda item: (item["name"] or "", item["pattern"]),
        )

        path = Path(settings.BASE_DIR) / snapshot_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(entries, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        self.stdout.write(f"URL snapshot written: {path} ({len(entries)} named route entries).")

    def _smoke_templates(self):
        failures = []
        factory = RequestFactory()
        request = factory.get("/release-audit/")
        request.user = AnonymousUser()
        context = render_context()

        for template_name in MOVED_TEMPLATE_NAMES:
            try:
                render_to_string(template_name, context=context, request=request)
            except Exception as exc:
                failures.append(f"Template {template_name!r} failed to render: {exc}")

        self.stdout.write(f"Moved templates smoke-rendered: {len(MOVED_TEMPLATE_NAMES)}.")
        return failures
