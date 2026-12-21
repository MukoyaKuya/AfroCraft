"""Rename Payout.advocate -> creator (data preserved)."""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("payments", "0004_wallet_non_negative_balance"),
        ("profiles", "0010_creative_marketplace_rename"),
    ]

    operations = [
        migrations.RemoveIndex(
            model_name='payout',
            name='payout_adv_status_idx',
        ),
        migrations.RenameField("Payout", "advocate", "creator"),
        migrations.AddIndex(
            model_name='payout',
            index=models.Index(fields=['creator', 'status'], name='payout_adv_status_idx'),
        ),
    ]
