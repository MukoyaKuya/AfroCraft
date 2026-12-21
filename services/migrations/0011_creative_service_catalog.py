"""Replace the seeded legal service catalogue with a creative one.

Migration 0002/0006 seeded legal services (contract drafting, company
registration, litigation support, …) and legal categories (Civil Law, Family
Law, …). Those are deleted here — together with creator assignments/onboarding
requests that only pointed at them — and a creative catalogue is seeded.
Services/categories created by admins with other slugs are left untouched.
"""

from django.db import migrations

LEGAL_SERVICE_SLUGS = [
    "contract-drafting", "company-registration", "legal-consultation", "property-transactions",
    "employment-matters", "family-divorce", "litigation-support", "notarization-services",
    "legal-compliance",
]
LEGAL_CATEGORY_SLUGS = [
    "civil-law", "criminal-law", "commercial-law", "family-law", "property-law",
    "employment-law", "tax-law", "compliance",
]

CATEGORIES = {
    "design-creative": ("Design & Creative", "Brand identity, UI/UX, and visual design."),
    "development-tech": ("Development & Tech", "Websites, apps, data, AI, and security."),
    "marketing-content": ("Marketing & Content", "Copywriting, SEO, and digital marketing."),
    "media-audio": ("Video, Animation & Audio", "Video editing, motion graphics, music, and sound."),
    "business-support": ("Business & Support", "Strategy, e-commerce, and virtual assistance."),
    "general-services": ("General Services", "Other creative and digital services."),
}

BENEFITS = [
    "Verified creators with reviewed portfolios",
    "M-Pesa escrow: pay per approved milestone",
    "Clear scope, deliverables, and timelines up front",
]

SERVICES = [
    ("Brand Identity Design", "brand-identity", "design-creative", "GRAPHIC_DESIGN", "From KSh 15,000",
     "Logos, colour palettes, typography, and brand guidelines.",
     ["Logo design", "Brand guidelines", "Packaging", "Social media kit"]),
    ("UI/UX & Product Design", "ui-ux-design", "design-creative", "UI_UX", "From KSh 25,000",
     "Wireframes, Figma prototypes, and design systems for web and mobile.",
     ["Wireframes", "Clickable prototype", "Design system", "Usability review"]),
    ("Website & App Development", "web-app-development", "development-tech", "WEB_DEV", "From KSh 40,000",
     "Websites, web apps, and mobile apps built and launched.",
     ["Business website", "Web application", "Mobile app", "API integration"]),
    ("AI, Data & Automation", "ai-data-automation", "development-tech", "AI_DATA", "From KSh 30,000",
     "Dashboards, data pipelines, chatbots, and workflow automation.",
     ["Analytics dashboard", "Chatbot", "Data cleaning", "Automation"]),
    ("Cybersecurity & Cloud", "cybersecurity-cloud", "development-tech", "CYBERSECURITY", "From KSh 35,000",
     "Security reviews, cloud setup, and DevOps hardening.",
     ["Security audit", "Cloud deployment", "Backups & monitoring", "Hardening"]),
    ("Content & Copywriting", "content-copywriting", "marketing-content", "CONTENT_WRITING", "From KSh 5,000",
     "Website copy, blog articles, and brand messaging.",
     ["Website copy", "Blog articles", "Product descriptions", "Newsletters"]),
    ("Digital Marketing & SEO", "digital-marketing-seo", "marketing-content", "DIGITAL_MARKETING", "From KSh 12,000",
     "SEO, paid ads, and social media campaigns.",
     ["SEO audit", "Google & Meta ads", "Social media management", "Email campaigns"]),
    ("Video Editing & Animation", "video-animation", "media-audio", "VIDEO_ANIMATION", "From KSh 10,000",
     "Edited reels, explainers, motion graphics, and 2D/3D animation.",
     ["Short-form reels", "Explainer video", "Motion graphics", "YouTube editing"]),
    ("Audio & Music Production", "audio-music-production", "media-audio", "AUDIO_MUSIC", "From KSh 8,000",
     "Mixing, mastering, podcasts, voiceovers, and sound design.",
     ["Mixing & mastering", "Podcast editing", "Voiceover", "Jingles"]),
    ("Business & Growth Consulting", "business-growth-consulting", "business-support", "BUSINESS_CONSULTING",
     "From KSh 10,000", "Pitch decks, go-to-market plans, and growth strategy.",
     ["Pitch deck", "Business plan", "Market research", "Growth strategy"]),
    ("E-Commerce Store Setup", "ecommerce-store-setup", "business-support", "COMMERCIAL", "From KSh 20,000",
     "Shopify/WooCommerce stores with M-Pesa checkout.",
     ["Store setup", "Product listings", "Payment integration", "Store redesign"]),
    ("Virtual Assistance", "virtual-assistance", "business-support", "VIRTUAL_ASSISTANCE", "From KSh 4,000",
     "Admin support, customer service, and operations help.",
     ["Inbox management", "Data entry", "Customer support", "Scheduling"]),
]


def forwards(apps, schema_editor):
    Service = apps.get_model("services", "Service")
    ServiceCategory = apps.get_model("services", "ServiceCategory")

    Service.objects.filter(slug__in=LEGAL_SERVICE_SLUGS).delete()
    ServiceCategory.objects.filter(slug__in=LEGAL_CATEGORY_SLUGS).delete()

    categories = {}
    for order, (slug, (name, description)) in enumerate(CATEGORIES.items(), start=1):
        categories[slug], _ = ServiceCategory.objects.update_or_create(
            slug=slug,
            defaults={"name": name, "description": description, "sort_order": order * 10, "is_active": True},
        )

    for order, (name, slug, category, skill, price, description, types) in enumerate(SERVICES, start=1):
        if Service.objects.filter(slug=slug).exists():
            continue
        Service.objects.create(
            name=name,
            slug=slug,
            category=categories[category],
            skill_category=skill,
            base_price_note=price,
            description=description,
            about_text=description,
            common_types=types,
            benefits=BENEFITS,
            sort_order=order * 10,
            is_active=True,
        )


class Migration(migrations.Migration):

    dependencies = [
        ("services", "0010_service_name_help_text"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
