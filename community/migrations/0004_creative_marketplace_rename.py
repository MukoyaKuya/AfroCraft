"""Rename Question.practice_area -> skill_category, map legal values, drop legal trivia."""

from django.db import migrations, models

CREATIVE_SKILLS = {
    "WEB_DEV", "UI_UX", "GRAPHIC_DESIGN", "CONTENT_WRITING", "DIGITAL_MARKETING",
    "VIDEO_ANIMATION", "AI_DATA", "AUDIO_MUSIC", "BUSINESS_CONSULTING", "COMMERCIAL",
    "VIRTUAL_ASSISTANCE", "CYBERSECURITY", "OTHER",
}


def map_legacy_skills_forward(apps, schema_editor):
    Question = apps.get_model("community", "Question")
    (
        Question.objects.exclude(practice_area__in=CREATIVE_SKILLS)
        .exclude(practice_area="")
        .exclude(practice_area__isnull=True)
        .update(practice_area="OTHER")
    )


class Migration(migrations.Migration):

    dependencies = [
        ("community", "0003_alter_question_practice_area"),
    ]

    operations = [
        migrations.RunPython(map_legacy_skills_forward, migrations.RunPython.noop),
        migrations.RemoveIndex(
            model_name='question',
            name='question_practice_idx',
        ),
        migrations.RenameField("Question", "practice_area", "skill_category"),
        migrations.DeleteModel("TriviaAttempt"),
        migrations.DeleteModel("LegalTrivia"),
        migrations.AddIndex(
            model_name='question',
            index=models.Index(fields=['skill_category', '-created_at'], name='question_practice_idx'),
        ),
    ]
