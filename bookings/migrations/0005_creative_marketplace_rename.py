"""Rename advocate -> creator on booking models (data preserved)."""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("bookings", "0004_appointment_appt_adv_stat_date_idx_and_more"),
        ("profiles", "0010_creative_marketplace_rename"),
    ]

    operations = [
        migrations.RemoveIndex(
            model_name='appointment',
            name='appt_advocate_date_idx',
        ),
        migrations.RemoveIndex(
            model_name='appointment',
            name='appt_adv_stat_date_idx',
        ),
        migrations.RenameField("AvailabilitySlot", "advocate", "creator"),
        migrations.RenameField("Appointment", "advocate", "creator"),
        migrations.RenameField("BookingEventType", "advocate", "creator"),
        migrations.AddIndex(
            model_name='appointment',
            index=models.Index(fields=['creator', '-date'], name='appt_creator_date_idx'),
        ),
        migrations.AddIndex(
            model_name='appointment',
            index=models.Index(fields=['creator', 'status', '-date'], name='appt_adv_stat_date_idx'),
        ),
    ]
