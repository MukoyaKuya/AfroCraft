from django.db import migrations

SERVICE_ICON_PATHS = {
    "land-search-transfer": "m3 11 9-7 9 7M5 10v10h14V10M8 20v-6h8v6M9 14h6",
    "canonical-land-search-transfer": "m3 11 9-7 9 7M5 10v10h14V10M8 20v-6h8v6M9 14h6",
    "lease-review": "M7 3h8l4 4v14H7zM15 3v5h4M10 12h5M10 16h5M5 7H3v14h4",
    "canonical-lease-review": "M7 3h8l4 4v14H7zM15 3v5h4M10 12h5M10 16h5M5 7H3v14h4",
    "canonical-family-mediation": "M9 10a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm6 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM4 21a5 5 0 0 1 10 0m-4 0a5 5 0 0 1 10 0",
    "family-mediation": "M9 10a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm6 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM4 21a5 5 0 0 1 10 0m-4 0a5 5 0 0 1 10 0",
}


def backfill_icons(apps, schema_editor):
    Service = apps.get_model("services", "Service")
    for slug, icon_path in SERVICE_ICON_PATHS.items():
        Service.objects.filter(slug=slug, icon_svg_path="").update(icon_svg_path=icon_path)


class Migration(migrations.Migration):

    dependencies = [
        ("services", "0003_seed_legal_compliance_service"),
    ]

    operations = [
        migrations.RunPython(backfill_icons, reverse_code=migrations.RunPython.noop),
    ]
