import logging
from datetime import datetime, timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from bookings.models import Appointment
from bookings.services.appointments import expire_stale_pending_appointments
from community.emails import EmailService

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Send appointment reminders and expire stale pending bookings'

    def add_arguments(self, parser):
        parser.add_argument(
            '--reminders-only',
            action='store_true',
            help='Only send reminders, skip expiry',
        )
        parser.add_argument(
            '--expire-only',
            action='store_true',
            help='Only expire stale appointments, skip reminders',
        )
        parser.add_argument(
            '--hours-before',
            type=int,
            default=24,
            help='Send reminders for appointments within this many hours (default: 24)',
        )

    def handle(self, *args, **options):
        reminders_only = options['reminders_only']
        expire_only = options['expire_only']
        hours_before = options['hours_before']

        if not expire_only:
            self._send_reminders(hours_before)

        if not reminders_only:
            self._expire_stale()

    def _send_reminders(self, hours_before):
        """Send reminders for upcoming confirmed appointments."""
        now = timezone.now()
        window_start = now
        window_end = now + timedelta(hours=hours_before)

        upcoming = Appointment.objects.filter(
            status=Appointment.Status.CONFIRMED,
            date__gte=window_start.date(),
            date__lte=window_end.date(),
        ).select_related('client', 'creator', 'creator__user')

        sent = 0
        for appointment in upcoming:
            # Combine date + time for precise window check
            apt_datetime = timezone.make_aware(
                datetime.combine(appointment.date, appointment.time)
            )
            if window_start <= apt_datetime <= window_end:
                try:
                    EmailService.send_appointment_reminder(appointment)
                    sent += 1
                    self.stdout.write(f"  Reminder sent for appointment #{appointment.id}")
                except Exception as e:
                    logger.error(f"Failed to send reminder for appointment #{appointment.id}: {e}")

        self.stdout.write(self.style.SUCCESS(f"Sent {sent} appointment reminders."))

    def _expire_stale(self):
        """Expire pending appointments that haven't been paid."""
        count = expire_stale_pending_appointments()
        self.stdout.write(self.style.SUCCESS(f"Expired {count} stale pending appointments."))
