from datetime import timedelta

from django.test import SimpleTestCase
from django.utils import timezone

from common.time_utils import precise_relative_time


class PreciseRelativeTimeTests(SimpleTestCase):
    def setUp(self):
        self.now = timezone.datetime(2026, 6, 3, 14, 32, tzinfo=timezone.get_current_timezone())

    def test_recent_past_uses_seconds(self):
        value = self.now - timedelta(seconds=42)

        self.assertEqual(precise_relative_time(value, now=self.now), "42 seconds ago")

    def test_weeks_include_remaining_days(self):
        value = self.now - timedelta(days=16, hours=4)

        self.assertEqual(precise_relative_time(value, now=self.now), "2 weeks, 2 days, 4 hours ago")

    def test_calendar_months_include_weeks(self):
        value = timezone.datetime(2026, 4, 17, 13, 0, tzinfo=timezone.get_current_timezone())

        self.assertEqual(precise_relative_time(value, now=self.now), "1 month, 2 weeks, 3 days ago")

    def test_calendar_months_include_hours_when_no_full_day_remains(self):
        value = timezone.datetime(2026, 4, 19, 21, 16, tzinfo=timezone.get_current_timezone())

        self.assertEqual(precise_relative_time(value, now=self.now), "1 month, 2 weeks, 17 hours ago")

    def test_years_include_remaining_months(self):
        value = timezone.datetime(2024, 3, 3, 14, 32, tzinfo=timezone.get_current_timezone())

        self.assertEqual(precise_relative_time(value, now=self.now), "2 years, 3 months ago")

    def test_future_time_is_explicit(self):
        value = self.now + timedelta(minutes=3, seconds=12)

        self.assertEqual(precise_relative_time(value, now=self.now), "in 3 minutes, 12 seconds")
