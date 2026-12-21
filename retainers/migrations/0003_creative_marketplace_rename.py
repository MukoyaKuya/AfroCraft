"""Rename RetainerPlan.advocate -> creator (data preserved)."""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("retainers", "0002_initial"),
        ("profiles", "0010_creative_marketplace_rename"),
    ]

    operations = [
        migrations.RenameField("RetainerPlan", "advocate", "creator"),
    ]
