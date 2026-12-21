"""Rename the legacy legal-marketplace models/fields to the creative-marketplace domain.

Data is preserved: models and fields are renamed in place. Legal-only fields
(bar number, case counts, police clearance) are dropped, and legacy legal skill
values are mapped to ``OTHER``.
"""

from django.db import migrations, models

CREATIVE_SKILLS = {
    "WEB_DEV", "UI_UX", "GRAPHIC_DESIGN", "CONTENT_WRITING", "DIGITAL_MARKETING",
    "VIDEO_ANIMATION", "AI_DATA", "AUDIO_MUSIC", "BUSINESS_CONSULTING", "COMMERCIAL",
    "VIRTUAL_ASSISTANCE", "CYBERSECURITY", "OTHER",
}


def map_legacy_skills_forward(apps, schema_editor):
    LawyerProfile = apps.get_model("profiles", "LawyerProfile")
    LawyerProfile.objects.exclude(practice_area__in=CREATIVE_SKILLS).update(practice_area="OTHER")


class Migration(migrations.Migration):

    dependencies = [
        ("profiles", "0009_populate_skill_categories"),
        ("users", "0003_migrate_legacy_roles"),
        # Older migrations in these apps reference the legacy profile models by
        # name, so they must run before the models are renamed (fresh databases).
        ("bookings", "0004_appointment_appt_adv_stat_date_idx_and_more"),
        ("content", "0003_alter_article_author_and_more"),
        ("marketplace", "0005_purchase_payment_state_and_asset_validators"),
        ("payments", "0004_wallet_non_negative_balance"),
        ("retainers", "0002_initial"),
        ("services", "0007_alter_service_practice_area"),
        ("jobs", "0006_alter_legaljob_job_type_alter_legaljob_practice_area"),
    ]

    operations = [
        migrations.RunPython(map_legacy_skills_forward, migrations.RunPython.noop),
        migrations.RemoveIndex(
            model_name='lawyerprofile',
            name='lawyer_city_practice_idx',
        ),
        migrations.RemoveIndex(
            model_name='lawyerprofile',
            name='lawyer_pract_verif_rate_idx',
        ),
        migrations.RemoveIndex(
            model_name='profileview',
            name='profileview_lawyer_viewed_idx',
        ),
        # Drop legal-only fields first (before renames) so SQLite table rebuilds
        # see a state whose indexes still match the original column names.
        migrations.RemoveConstraint("LawyerProfile", "cases_won_lte_cases_handled"),
        migrations.RemoveField("LawyerProfile", "police_clearance_certificate"),
        migrations.RemoveField("LawyerProfile", "cases_handled"),
        migrations.RemoveField("LawyerProfile", "cases_won"),
        migrations.RemoveField("LawyerProfile", "law_society_number"),
        # ── models ────────────────────────────────────────────────────────
        migrations.RenameModel("PracticeArea", "SkillCategory"),
        migrations.RenameModel("LawFirm", "Agency"),
        migrations.RenameModel("LawFirmImage", "AgencyImage"),
        migrations.RenameModel("LawyerProfile", "CreatorProfile"),
        migrations.RenameModel("SavedLawyer", "SavedCreator"),
        # ── agency fields ─────────────────────────────────────────────────
        migrations.RenameField("Agency", "practice_areas", "skill_categories"),
        migrations.RenameField("Agency", "practice_areas_rel", "skill_categories_rel"),
        migrations.RenameField("Agency", "advocate_count", "creator_count"),
        migrations.RenameField("AgencyImage", "firm", "agency"),
        # ── creator profile fields ────────────────────────────────────────
        migrations.RenameField("CreatorProfile", "firm", "agency"),
        migrations.RenameField("CreatorProfile", "practice_area", "skill_category"),
        migrations.RenameField("CreatorProfile", "law_degree_certificate", "qualification_certificate"),
        # ── related models ────────────────────────────────────────────────
        migrations.RenameField("SavedCreator", "lawyer", "creator"),
        migrations.RenameField("ProfileView", "lawyer", "creator"),
        migrations.RenameField("ClientRecommendation", "lawyer", "creator"),
        migrations.RenameField("Sponsorship", "advocate", "creator"),
        migrations.RenameField("Testimonial", "advocate", "creator"),
        migrations.AddIndex(
            model_name='creatorprofile',
            index=models.Index(fields=['city', 'skill_category'], name='creator_city_practice_idx'),
        ),
        migrations.AddIndex(
            model_name='creatorprofile',
            index=models.Index(fields=['skill_category', 'is_verified', '-rating'], name='creator_pract_verif_rate_idx'),
        ),
        migrations.AddIndex(
            model_name='profileview',
            index=models.Index(fields=['creator', '-viewed_at'], name='profileview_creator_viewed_idx'),
        ),
    ]
