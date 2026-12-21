"""Rename LawyerService -> CreatorService and lawyer -> creator fields (data preserved)."""

from django.db import migrations, models

CREATIVE_SKILLS = {
    "WEB_DEV", "UI_UX", "GRAPHIC_DESIGN", "CONTENT_WRITING", "DIGITAL_MARKETING",
    "VIDEO_ANIMATION", "AI_DATA", "AUDIO_MUSIC", "BUSINESS_CONSULTING", "COMMERCIAL",
    "VIRTUAL_ASSISTANCE", "CYBERSECURITY", "OTHER",
}


def map_legacy_skills_forward(apps, schema_editor):
    Service = apps.get_model("services", "Service")
    Service.objects.exclude(practice_area__in=CREATIVE_SKILLS).exclude(practice_area="").exclude(practice_area__isnull=True).update(practice_area="OTHER")


class Migration(migrations.Migration):

    dependencies = [
        ("services", "0007_alter_service_practice_area"),
        ("profiles", "0010_creative_marketplace_rename"),
    ]

    operations = [
        migrations.RunPython(map_legacy_skills_forward, migrations.RunPython.noop),
        migrations.RemoveConstraint(
            model_name='lawyerservice',
            name='unique_lawyer_service',
        ),
        migrations.RemoveConstraint(
            model_name='serviceonboardingrequest',
            name='unique_pending_service_onboarding_request',
        ),
        migrations.RenameModel("LawyerService", "CreatorService"),
        migrations.RenameField("CreatorService", "lawyer", "creator"),
        migrations.RenameField("ServiceProviderAccess", "lawyer", "creator"),
        migrations.RenameField("ServiceOnboardingRequest", "lawyer", "creator"),
        migrations.RenameField("Service", "practice_area", "skill_category"),
        migrations.AddConstraint(
            model_name='creatorservice',
            constraint=models.UniqueConstraint(fields=('creator', 'service'), name='unique_creator_service'),
        ),
        migrations.AddConstraint(
            model_name='serviceonboardingrequest',
            constraint=models.UniqueConstraint(condition=models.Q(('service__isnull', False), ('status', 'PENDING')), fields=('creator', 'service'), name='unique_pending_service_onboarding_request'),
        ),
    ]
