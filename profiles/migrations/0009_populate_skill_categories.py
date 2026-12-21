# Data migration to seed digital skill categories

from django.db import migrations

SKILL_CATEGORIES = [
    {
        "name": "Web & App Development",
        "slug": "web-app-development",
        "description": "Full-stack web applications, mobile apps, frontend and backend development.",
        "icon": "code",
    },
    {
        "name": "UI/UX & Product Design",
        "slug": "ui-ux-product-design",
        "description": "Wireframing, prototyping, user experience research, and design systems in Figma.",
        "icon": "layout",
    },
    {
        "name": "Graphic & Brand Identity",
        "slug": "graphic-brand-identity",
        "description": "Logos, brand guidelines, packaging, print graphics, and vector illustration.",
        "icon": "palette",
    },
    {
        "name": "Content & Copywriting",
        "slug": "content-copywriting",
        "description": "SEO articles, copywriting, technical writing, whitepapers, and brand messaging.",
        "icon": "file-text",
    },
    {
        "name": "Digital Marketing & SEO",
        "slug": "digital-marketing-seo",
        "description": "Search engine optimization, social media marketing, ads management, and growth strategies.",
        "icon": "trending-up",
    },
    {
        "name": "Video Editing & Animation",
        "slug": "video-editing-animation",
        "description": "Post-production, motion graphics, 2D/3D animation, reels, and video production.",
        "icon": "video",
    },
    {
        "name": "AI, Machine Learning & Data",
        "slug": "ai-data-solutions",
        "description": "AI integration, LLMs, data analysis, dashboard building, and automation pipelines.",
        "icon": "cpu",
    },
    {
        "name": "Audio & Music Production",
        "slug": "audio-music-production",
        "description": "Sound design, podcast editing, audio mixing & mastering, and voiceovers.",
        "icon": "headphones",
    },
    {
        "name": "Business & Growth Consulting",
        "slug": "business-growth-consulting",
        "description": "Startup strategy, business planning, operations optimization, and market research.",
        "icon": "briefcase",
    },
]


def seed_categories_forward(apps, schema_editor):
    PracticeArea = apps.get_model('profiles', 'PracticeArea')
    for cat in SKILL_CATEGORIES:
        PracticeArea.objects.update_or_create(
            slug=cat["slug"],
            defaults={
                "name": cat["name"],
                "description": cat["description"],
                "icon": cat.get("icon", "briefcase"),
            },
        )


def seed_categories_backward(apps, schema_editor):
    PracticeArea = apps.get_model('profiles', 'PracticeArea')
    slugs = [c["slug"] for c in SKILL_CATEGORIES]
    PracticeArea.objects.filter(slug__in=slugs).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('profiles', '0008_alter_lawfirm_options_alter_practicearea_options_and_more'),
    ]

    operations = [
        migrations.RunPython(seed_categories_forward, seed_categories_backward),
    ]
