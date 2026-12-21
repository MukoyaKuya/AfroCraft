"""Map legacy legal AI categories to OTHER."""

from django.db import migrations

CREATIVE_SKILLS = {
    "WEB_DEV", "UI_UX", "GRAPHIC_DESIGN", "CONTENT_WRITING", "DIGITAL_MARKETING",
    "VIDEO_ANIMATION", "AI_DATA", "AUDIO_MUSIC", "BUSINESS_CONSULTING", "COMMERCIAL",
    "VIRTUAL_ASSISTANCE", "CYBERSECURITY", "OTHER",
}


def forwards(apps, schema_editor):
    AIChatSession = apps.get_model("ai_assistant", "AIChatSession")
    AIChatSession.objects.exclude(suggested_category__in=CREATIVE_SKILLS).exclude(suggested_category="").update(
        suggested_category="OTHER"
    )


class Migration(migrations.Migration):

    dependencies = [
        ("ai_assistant", "0004_alter_aichatsession_suggested_category"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
