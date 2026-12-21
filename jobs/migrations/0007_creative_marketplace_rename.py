"""Rename LegalJob -> Job and drop legal job types / skill values (data preserved)."""

from django.db import migrations, models

CREATIVE_SKILLS = {
    "WEB_DEV", "UI_UX", "GRAPHIC_DESIGN", "CONTENT_WRITING", "DIGITAL_MARKETING",
    "VIDEO_ANIMATION", "AI_DATA", "AUDIO_MUSIC", "BUSINESS_CONSULTING", "COMMERCIAL",
    "VIRTUAL_ASSISTANCE", "CYBERSECURITY", "OTHER",
}
LEGACY_JOB_TYPES = {"CONSULT": "CONSULTING", "COURT": "OTHER", "DOCS": "OTHER", "RESEARCH": "OTHER", "COMPLIANCE": "OTHER"}


def map_legacy_values_forward(apps, schema_editor):
    LegalJob = apps.get_model("jobs", "LegalJob")
    for old, new in LEGACY_JOB_TYPES.items():
        LegalJob.objects.filter(job_type=old).update(job_type=new)
    LegalJob.objects.exclude(practice_area__in=CREATIVE_SKILLS).update(practice_area="OTHER")


class Migration(migrations.Migration):

    dependencies = [
        ("jobs", "0006_alter_legaljob_job_type_alter_legaljob_practice_area"),
        ("profiles", "0010_creative_marketplace_rename"),
    ]

    operations = [
        migrations.RunPython(map_legacy_values_forward, migrations.RunPython.noop),
        migrations.RemoveIndex(
            model_name='legaljob',
            name='legaljob_practice_status_idx',
        ),
        migrations.RenameModel("LegalJob", "Job"),
        migrations.RenameField("Job", "practice_area", "skill_category"),
        migrations.AddIndex(
            model_name='job',
            index=models.Index(fields=['skill_category', 'status'], name='job_practice_status_idx'),
        ),
    ]
