"""Map legacy legal template categories to creative-marketplace categories."""

from django.db import migrations

CONTRACT_LIKE = ["NDA", "SERVICE"]
LEGAL_ONLY = ["EMPLOYMENT", "LEASE", "SALE", "PARTNERSHIP", "POA", "DEMAND"]


def forwards(apps, schema_editor):
    DocumentTemplate = apps.get_model("marketplace", "DocumentTemplate")
    DocumentTemplate.objects.filter(category__in=CONTRACT_LIKE).update(category="CONTRACT_DOC")
    DocumentTemplate.objects.filter(category__in=LEGAL_ONLY).update(category="OTHER")


class Migration(migrations.Migration):

    dependencies = [
        ("marketplace", "0006_creative_marketplace_cleanup"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
