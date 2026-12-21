from django.db import migrations


def seed_legal_compliance_service(apps, schema_editor):
    Service = apps.get_model("services", "Service")
    Service.objects.update_or_create(
        slug="legal-compliance",
        defaults={
            "name": "Legal Compliance",
            "description": "Compliance reviews, regulatory filings, policies and risk controls.",
            "practice_area": "LEGAL_COMPLIANCE",
            "base_price_note": "From KSh 7,000",
            "icon_svg_path": "M9 12.75 11.25 15 15 9.75M12 3l7 4v5c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V7l7-4Z",
            "about_text": "Stay aligned with Kenyan regulatory obligations. Our advocates help with compliance audits, policy drafting, licensing, data protection readiness, and ongoing risk reviews.",
            "common_types": [
                {"name": "Regulatory Compliance Audits", "slug": "audits"},
                {"name": "Data Protection Readiness", "slug": "data-protection"},
                {"name": "Licensing & Permits", "slug": "licensing"},
                {"name": "Internal Policies", "slug": "policies"},
                {"name": "Risk Reviews", "slug": "risk-reviews"},
            ],
        },
    )


def remove_legal_compliance_service(apps, schema_editor):
    Service = apps.get_model("services", "Service")
    Service.objects.filter(slug="legal-compliance").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("services", "0002_seed_default_services"),
    ]

    operations = [
        migrations.RunPython(seed_legal_compliance_service, reverse_code=remove_legal_compliance_service),
    ]
