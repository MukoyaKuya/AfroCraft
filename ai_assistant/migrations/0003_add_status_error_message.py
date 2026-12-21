# Generated manually for async AI chat via Celery
# Adds status tracking + error_message to AIChatSession

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("ai_assistant", "0002_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="aichatsession",
            name="error_message",
            field=models.TextField(
                blank=True,
                default="",
                help_text="Error message if the AI response failed",
            ),
        ),
        migrations.AddField(
            model_name="aichatsession",
            name="status",
            field=models.CharField(
                choices=[
                    ("WAITING", "Waiting"),
                    ("PROCESSING", "Processing"),
                    ("COMPLETE", "Complete"),
                    ("ERROR", "Error"),
                ],
                default="WAITING",
                help_text="Processing status of the AI response",
                max_length=20,
            ),
        ),
    ]
