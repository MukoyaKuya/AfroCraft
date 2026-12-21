from django.apps import apps
from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = "Manually create missing job-owned tables from Django model metadata"

    def handle(self, *args, **options):
        job_models = [
            apps.get_model("jobs", "ExternalJob"),
            apps.get_model("jobs", "PlatformJob"),
            apps.get_model("jobs", "JobApplication"),
        ]
        existing_tables = set(connection.introspection.table_names())
        created_tables = []

        with connection.schema_editor() as schema_editor:
            for model in job_models:
                table_name = model._meta.db_table
                if table_name in existing_tables:
                    self.stdout.write(f"{table_name} already exists; skipping")
                    continue

                schema_editor.create_model(model)
                existing_tables.add(table_name)
                created_tables.append(table_name)

        if created_tables:
            self.stdout.write(self.style.SUCCESS(f"Created missing job tables: {', '.join(created_tables)}"))
        else:
            self.stdout.write(self.style.SUCCESS("All job tables already exist"))
