"""Map legal document categories (court order, evidence) to OTHER."""

from django.db import migrations


def forwards(apps, schema_editor):
    Document = apps.get_model("documents", "Document")
    Document.objects.filter(category__in=["COURT_ORDER", "EVIDENCE"]).update(category="OTHER")


class Migration(migrations.Migration):

    dependencies = [
        ("documents", "0002_initial"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
