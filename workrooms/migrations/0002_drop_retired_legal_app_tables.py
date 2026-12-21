"""Drop tables left behind by the retired legal-only apps.

The ``revision`` (KSL bar-exam revision) and ``research`` (Kenya Law judgments)
apps were removed from the codebase. Databases that ever had them installed still
contain their ``revision_*`` / ``research_*`` tables. This migration drops those
tables if present and removes the stale content types. On fresh databases it is
a no-op.
"""

from django.db import migrations

RETIRED_APP_LABELS = ("revision", "research", "case_rooms")
RETIRED_TABLE_PREFIXES = ("revision_", "research_")


def drop_retired_tables(apps, schema_editor):
    connection = schema_editor.connection
    qn = schema_editor.quote_name
    tables = [
        name
        for name in connection.introspection.table_names()
        if name.startswith(RETIRED_TABLE_PREFIXES)
    ]
    cascade = " CASCADE" if connection.vendor == "postgresql" else ""
    # Retry so tables referenced by other retired tables are dropped after them
    # on backends without CASCADE.
    for _ in range(len(tables) + 1):
        remaining = []
        for table in tables:
            try:
                with connection.cursor() as cursor:
                    cursor.execute(f"DROP TABLE IF EXISTS {qn(table)}{cascade}")
            except Exception:
                remaining.append(table)
        if not remaining:
            break
        tables = remaining

    ContentType = apps.get_model("contenttypes", "ContentType")
    ContentType.objects.filter(app_label__in=RETIRED_APP_LABELS).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("contenttypes", "0002_remove_content_type_name"),
        ("workrooms", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(drop_retired_tables, migrations.RunPython.noop),
    ]
