from django.db import migrations


def seed_services(apps, schema_editor):
    Service = apps.get_model("services", "Service")
    services_to_create = [
        {
            "name": "Contract Drafting",
            "slug": "contract-drafting",
            "description": "Drafting, reviewing and negotiating contracts tailored to your needs.",
            "practice_area": "COMMERCIAL",
            "base_price_note": "From KSh 5,000",
            "icon_svg_path": "M8 3h7l4 4v14H8zM15 3v5h4M11 12h5m-5 4h3M5 7h3v14H5z",
            "about_text": "A well-drafted contract protects your rights, minimizes risks, and sets clear expectations. Our advocates draft custom, legally binding contracts that are tailored to your specific business or personal needs.",
            "common_types": [
                {"name": "Employment Contracts", "slug": "employment"},
                {"name": "Service Agreements", "slug": "service"},
                {"name": "NDAs & Confidentiality", "slug": "nda"},
                {"name": "Partnership Agreements", "slug": "partnership"},
                {"name": "Lease Agreements", "slug": "lease"},
                {"name": "Sale Agreements", "slug": "sale"},
            ],
        },
        {
            "name": "Company Registration",
            "slug": "company-registration",
            "description": "Register your business with KRA, CIPC and other regulators.",
            "practice_area": "CORPORATE",
            "base_price_note": "From KSh 8,000",
            "icon_svg_path": "M4 10h16M6 10v9m4-9v9m4-9v9m4-9v9M3 21h18M12 3l8 5H4l8-5Z",
            "about_text": "Establish your business on solid legal ground. Our advocates help you choose the right business structure, register with the registrar of companies, register for tax compliance, and obtain necessary permits.",
            "common_types": [
                {"name": "Private Limited Company", "slug": "ltd"},
                {"name": "Sole Proprietorship", "slug": "sole"},
                {"name": "Partnerships", "slug": "partnership"},
                {"name": "Foreign Branch Office", "slug": "foreign"},
                {"name": "NGOs & Trusts", "slug": "ngo"},
                {"name": "Business Name Search", "slug": "name-search"},
            ],
        },
        {
            "name": "Legal Consultation",
            "slug": "legal-consultation",
            "description": "Get expert legal advice on your rights and obligations.",
            "practice_area": "CIVIL_LITIGATION",
            "base_price_note": "From KSh 2,500",
            "icon_svg_path": "M8 10h.01M12 10h.01M16 10h.01M21 11.5c0 4.142-4.03 7.5-9 7.5a10.6 10.6 0 0 1-3.2-.49L3 20l1.52-4.05A7.05 7.05 0 0 1 3 11.5C3 7.358 7.03 4 12 4s9 3.358 9 7.5Z",
            "about_text": "Consult with experienced advocates to understand your legal options. Get clear advice on civil matters, commercial disputes, family issues, or criminal defenses.",
            "common_types": [
                {"name": "General Legal Advice", "slug": "general"},
                {"name": "Business Strategy Consult", "slug": "business"},
                {"name": "Case Evaluation", "slug": "evaluation"},
                {"name": "Contract Interpretation", "slug": "interpretation"},
            ],
        },
        {
            "name": "Property Transactions",
            "slug": "property-transactions",
            "description": "Sale agreements, due diligence and property transfer services.",
            "practice_area": "CONVEYANCING",
            "base_price_note": "From KSh 10,000",
            "icon_svg_path": "M7 3h8l4 4v14H7zM15 3v5h4M10 12h5M10 16h3M5 9H3v12h4",
            "about_text": "Safeguard your real estate investments. We assist with searching land registries, drafting sale agreements, executing transfers, and ensuring clear title registration.",
            "common_types": [
                {"name": "Land Title Search", "slug": "search"},
                {"name": "Sale Agreements", "slug": "sale"},
                {"name": "Property Transfer & Registration", "slug": "transfer"},
                {"name": "Lease Agreement Review", "slug": "lease-review"},
            ],
        },
        {
            "name": "Employment Matters",
            "slug": "employment-matters",
            "description": "Employment contracts, dismissals, disputes and workplace policies.",
            "practice_area": "EMPLOYMENT",
            "base_price_note": "From KSh 6,000",
            "icon_svg_path": "M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2m-9 0h10a2 2 0 0 1 2 2v10H6V9a2 2 0 0 1 2-2Zm-2 5h12",
            "about_text": "Protect your rights as an employer or employee. Our advocates handle employment contracts, guide redundancy procedures, resolve unfair termination claims, and draft HR policies.",
            "common_types": [
                {"name": "HR Policy Drafting", "slug": "hr-policy"},
                {"name": "Employment Contracts", "slug": "contracts"},
                {"name": "Unfair Termination Claims", "slug": "termination"},
                {"name": "Disciplinary Hearing Guide", "slug": "disciplinary"},
            ],
        },
        {
            "name": "Family & Divorce",
            "slug": "family-divorce",
            "description": "Divorce, child custody, maintenance and family settlements.",
            "practice_area": "FAMILY",
            "base_price_note": "From KSh 7,500",
            "icon_svg_path": "M9 10a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm6 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM4 21a5 5 0 0 1 10 0m-4 0a5 5 0 0 1 10 0",
            "about_text": "Navigate delicate family matters with professional support. We assist with child custody, alimony, divorce proceedings, prenuptial agreements, and estate settlements.",
            "common_types": [
                {"name": "Divorce Petition", "slug": "divorce"},
                {"name": "Child Custody & Maintenance", "slug": "custody"},
                {"name": "Prenuptial Agreements", "slug": "prenup"},
                {"name": "Succession & Probate", "slug": "probate"},
            ],
        },
        {
            "name": "Litigation Support",
            "slug": "litigation-support",
            "description": "Court representation, filing, case management and documentation.",
            "practice_area": "CIVIL_LITIGATION",
            "base_price_note": "From KSh 15,000",
            "icon_svg_path": "M12 3v18M5 8h14M7 8l-3 6h6L7 8Zm10 0-3 6h6l-3-6ZM4 21h16",
            "about_text": "Get strong court representation. Our advocates draft pleadings, manage motions, represent you in civil trials, and guide you through appeal processes.",
            "common_types": [
                {"name": "Civil Suit Pleadings", "slug": "pleadings"},
                {"name": "Court Representation", "slug": "court"},
                {"name": "Injunction Applications", "slug": "injunction"},
                {"name": "Debt Recovery Litigation", "slug": "recovery"},
            ],
        },
        {
            "name": "Notarization Services",
            "slug": "notarization-services",
            "description": "Notarize documents for local and international use.",
            "practice_area": "GENERAL_PRACTICE",
            "base_price_note": "From KSh 1,500",
            "icon_svg_path": "M12 13a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm0 0v5m-4 3h8m-10 0h12",
            "about_text": "Authenticate your documents with a Notary Public. We verify identity, witness signing of deeds, certify academic documents, and notarize international power of attorneys.",
            "common_types": [
                {"name": "Power of Attorney Notarization", "slug": "poa"},
                {"name": "Affidavit Certification", "slug": "affidavit"},
                {"name": "Academic Certificate Verification", "slug": "academic"},
                {"name": "Deed Notarization", "slug": "deed"},
            ],
        },
    ]
    for s_data in services_to_create:
        Service.objects.update_or_create(slug=s_data["slug"], defaults=s_data)


def remove_services(apps, schema_editor):
    Service = apps.get_model("services", "Service")
    Service.objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("services", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_services, reverse_code=remove_services),
    ]
