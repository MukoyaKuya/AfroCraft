"""Rename the legacy "RIGHTS" article category value to "INSIGHTS"."""

from django.db import migrations


def forwards(apps, schema_editor):
    Article = apps.get_model("content", "Article")
    Article.objects.filter(category="RIGHTS").update(category="INSIGHTS")


def backwards(apps, schema_editor):
    Article = apps.get_model("content", "Article")
    Article.objects.filter(category="INSIGHTS").update(category="RIGHTS")


class Migration(migrations.Migration):

    dependencies = [
        ("content", "0003_alter_article_author_and_more"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
