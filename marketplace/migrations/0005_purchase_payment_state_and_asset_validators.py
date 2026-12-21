from django.db import migrations, models

import common.file_validators
import marketplace.validators


def mark_existing_purchases_completed(apps, schema_editor):
    Purchase = apps.get_model("marketplace", "TemplatePurchase")
    Purchase.objects.all().update(status="COMPLETED")


class Migration(migrations.Migration):
    dependencies = [("marketplace", "0004_alter_documenttemplate_category")]

    operations = [
        migrations.AddField(
            model_name="templatepurchase",
            name="checkout_request_id",
            field=models.CharField(blank=True, max_length=100, null=True, unique=True),
        ),
        migrations.AddField(
            model_name="templatepurchase",
            name="status",
            field=models.CharField(
                choices=[("PENDING", "Pending"), ("COMPLETED", "Completed"), ("FAILED", "Failed")],
                default="PENDING",
                max_length=20,
            ),
        ),
        migrations.RunPython(mark_existing_purchases_completed, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="documenttemplate",
            name="template_file",
            field=models.FileField(
                help_text="Upload a supported asset (maximum 50 MB).",
                upload_to="templates/documents/",
                validators=[marketplace.validators.validate_creator_asset_file],
            ),
        ),
        migrations.AlterField(
            model_name="documenttemplate",
            name="preview_image",
            field=models.ImageField(
                blank=True,
                help_text="Optional preview thumbnail",
                null=True,
                upload_to="templates/previews/",
                validators=[common.file_validators.validate_image_file],
            ),
        ),
    ]
