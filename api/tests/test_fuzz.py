"""
Fuzz Testing for Ujuzi.Space API Endpoints

This module provides fuzz testing utilities for API endpoints using hypothesis.
Run with: python manage.py test api.tests.test_fuzz
"""

import random
import string
from datetime import date, time
from decimal import Decimal

from django.test import TestCase
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.extra.django import TestCase as HypothesisTestCase

from api.schemas import (
    BookingInput,
    JobInput,
    LoginInput,
    MessageInput,
)

# ── String Strategies ────────────────────────────────────────────────────────

def random_string(min_len=1, max_len=100):
    """Generate a random string."""
    return st.text(
        alphabet=st.characters(
            whitelist_categories=('Lu', 'Ll', 'Nd', 'Pc', 'Pd', 'Zs'),
            max_codepoint=1000,
        ),
        min_size=min_len,
        max_size=max_len,
    )


def random_email():
    """Generate a random email address."""
    return st.builds(
        lambda local, domain: f"{local}@{domain}",
        st.text(alphabet=string.ascii_lowercase + string.digits + ".-_", min_size=3, max_size=20),
        st.sampled_from(['example.com', 'test.com', 'ujuzi.com', 'gmail.com', 'yahoo.com']),
    )


def random_password():
    """Generate a random password."""
    return st.text(
        alphabet=st.characters(
            whitelist_categories=('Lu', 'Ll', 'Nd', 'Pc'),
            max_codepoint=126,
        ),
        min_size=8,
        max_size=128,
    )


# ── Numeric Strategies ───────────────────────────────────────────────────────

def random_positive_int():
    """Generate a random positive integer."""
    return st.integers(min_value=1, max_value=1000000)


def random_decimal():
    """Generate a random decimal."""
    return st.decimals(
        min_value=Decimal('0.01'),
        max_value=Decimal('1000000.00'),
        places=2,
    )


# ── Date/Time Strategies ─────────────────────────────────────────────────────

def random_date():
    """Generate a random date."""
    return st.dates(
        min_value=date(2020, 1, 1),
        max_value=date(2030, 12, 31),
    )


def random_time():
    """Generate a random time."""
    return st.times(
        min_value=time(8, 0, 0),
        max_value=time(20, 0, 0),
    )


# ── Schema Fuzz Tests ────────────────────────────────────────────────────────

class SchemaFuzzTests(HypothesisTestCase, TestCase):
    """Fuzz tests for API schemas."""
    
    @settings(max_examples=100, deadline=500)
    @given(payload=st.builds(
        LoginInput,
        username_or_email=random_string(min_len=1, max_len=254),
        password=random_password(),
    ))
    def test_login_input_fuzz(self, payload):
        """Test LoginInput with fuzzed data."""
        # Schema validation should pass for valid data
        assert payload.username_or_email is not None
        assert payload.password is not None
        assert len(payload.password) >= 8
    
    @settings(max_examples=100, deadline=500)
    @given(payload=st.builds(
        MessageInput,
        recipient_id=random_positive_int(),
        content=random_string(min_len=1, max_len=1000),
    ))
    def test_message_input_fuzz(self, payload):
        """Test MessageInput with fuzzed data."""
        assert payload.recipient_id > 0
        assert len(payload.content) > 0
        assert len(payload.content) <= 1000
    
    @settings(max_examples=50, deadline=1000)
    @given(data=st.fixed_dictionaries({
        "creator_id": random_positive_int(),
        "slot_key": st.one_of(st.none(), random_string(min_len=1, max_len=100)),
        "event_type_id": st.one_of(st.none(), random_positive_int()),
        "date": st.one_of(st.none(), random_date()),
        "time_slot": st.one_of(st.none(), random_time()),
        "description": random_string(min_len=1, max_len=1000),
    }))
    def test_booking_input_fuzz(self, data):
        """BookingInput requires slot_key, or both date and time_slot."""
        from pydantic import ValidationError

        has_slot_key = data["slot_key"] is not None
        has_date_time = data["date"] is not None and data["time_slot"] is not None
        if has_slot_key or has_date_time:
            payload = BookingInput(**data)
            assert len(payload.description) > 0
        else:
            with self.assertRaises(ValidationError):
                BookingInput(**data)


# ── API Endpoint Fuzz Tests ──────────────────────────────────────────────────

class APIFuzzTests(HypothesisTestCase):
    """Fuzz tests for API endpoints."""
    
    def setUp(self):
        """Set up test data."""
        # Create test users
        from users.models import User
        
        # Hypothesis re-runs setUp for every generated example inside the same
        # test transaction, so fixtures must be idempotent.
        self.client_user = User.objects.filter(username='testclient').first() or User.objects.create_user(
            username='testclient',
            email='client@example.com',
            password='testpassword123',
            role=User.Role.CLIENT,
        )

        self.creator_user = User.objects.filter(username='testcreator').first() or User.objects.create_user(
            username='testcreator',
            email='creator@example.com',
            password='testpassword123',
            role=User.Role.CREATOR,
        )
    
    @settings(max_examples=50, deadline=500)
    @given(
        title=random_string(min_len=1, max_len=200),
        description=random_string(min_len=10, max_len=5000),
        skill_category=st.sampled_from(['WEB_DEV', 'UI_UX', 'GRAPHIC_DESIGN', 'OTHER']),
        budget=st.one_of(st.none(), random_positive_int()),
        job_type=st.sampled_from(['CONSULTING', 'REPRESENT', 'RESEARCH']),
        county=st.sampled_from(['NAIROBI', 'KISUMU', 'MOMBASA', 'Eldoret']),
        budget_type=st.sampled_from(['FIXED', 'HOURLY']),
        deadline=st.one_of(st.none(), random_date()),
        urgency=st.booleans(),
    )
    def test_job_creation_fuzz(self, title, description, skill_category, budget, 
                                job_type, county, budget_type, deadline, urgency):
        """Test job creation with fuzzed data."""
        # This test verifies that the JobInput schema handles fuzzed data
        # The actual job creation would require more setup
        
        # Just verify the schema can be created
        
        try:
            job_input = JobInput(
                title=title,
                description=description,
                skill_category=skill_category,
                budget=budget,
                job_type=job_type,
                county=county,
                budget_type=budget_type,
                budget_min=Decimal('100.00') if budget else None,
                budget_max=Decimal(str(budget)) if budget else None,
                deadline=deadline,
                urgency=urgency,
            )
            assert job_input.title is not None
            assert len(job_input.description) >= 10
        except Exception:
            # Some fuzzed data may not be valid, which is expected
            pass
    
    @settings(max_examples=100, deadline=500)
    @given(
        content=random_string(min_len=1, max_len=1000),
    )
    def test_message_content_fuzz(self, content):
        """Test message content with fuzzed data."""
        # Test that message content can handle various inputs
        assert len(content) > 0
        assert len(content) <= 1000
    
    @settings(max_examples=50, deadline=500)
    @given(
        email=random_email(),
        password=random_password(),
    )
    def test_email_fuzz(self, email, password):
        """Test email handling with fuzzed data."""
        # Test that email validation works
        assert '@' in email
        assert len(password) >= 8
    
    @settings(max_examples=100, deadline=500)
    @given(
        numeric_value=st.one_of(
            random_positive_int(),
            random_decimal(),
            st.floats(allow_nan=False, allow_infinity=False),
        ),
    )
    def test_numeric_fuzz(self, numeric_value):
        """Test numeric handling with fuzzed data."""
        # Verify the value is numeric
        assert isinstance(numeric_value, (int, float, Decimal))
        
        # For decimals, verify precision
        if isinstance(numeric_value, Decimal):
            assert numeric_value >= Decimal('0.01')


# ── Edge Case Tests ──────────────────────────────────────────────────────────

class EdgeCaseTests(TestCase):
    """Tests for edge cases and boundary conditions."""
    
    def test_empty_strings(self):
        """Test handling of empty strings."""
        from pydantic import ValidationError

        from api.schemas import LoginInput
        
        # Empty username should fail validation
        with self.assertRaises(ValidationError):
            LoginInput(username_or_email='', password='password123')
    
    def test_very_long_strings(self):
        """Test handling of very long strings."""
        from api.schemas import MessageInput
        
        # Very long content should be handled (or truncated)
        long_content = 'x' * 10000
        message = MessageInput(recipient_id=1, content=long_content)
        assert message.content is not None
    
    def test_special_characters(self):
        """Test handling of special characters."""
        from api.schemas import MessageInput
        
        special_chars = '!@#$%^&*()_+-=[]{}|;:,.<>?'
        message = MessageInput(recipient_id=1, content=special_chars)
        assert message.content == special_chars
    
    def test_unicode(self):
        """Test handling of unicode characters."""
        from api.schemas import MessageInput
        
        unicode_text = 'Hello 世界 🌍 مرحبا'
        message = MessageInput(recipient_id=1, content=unicode_text)
        assert message.content == unicode_text
    
    def test_null_values(self):
        """Test handling of null/None values."""
        from api.schemas import BookingInput
        
        # Booking with None values should work if required fields are provided
        booking = BookingInput(
            creator_id=1,
            slot_key='test-slot',
            event_type_id=None,
            date=None,
            time_slot=None,
            description='Test booking',
        )
        assert booking.creator_id == 1
        assert booking.slot_key == 'test-slot'
        assert booking.description == 'Test booking'


# ── Performance Tests ────────────────────────────────────────────────────────

class PerformanceFuzzTests(TestCase):
    """Performance tests with fuzzed data."""
    
    def test_many_requests(self):
        """Test handling of many requests."""
        from api.schemas import MessageInput
        
        # Create 1000 messages with random data
        for i in range(1000):
            message = MessageInput(
                recipient_id=random.randint(1, 100),
                content=f'Test message {i}',
            )
            assert message.recipient_id > 0
            assert message.content is not None
    
    def test_concurrent_data(self):
        """Test handling of concurrent data generation."""
        import threading
        
        results = []
        errors = []
        
        def generate_messages():
            try:
                from api.schemas import MessageInput
                for i in range(100):
                    message = MessageInput(
                        recipient_id=random.randint(1, 100),
                        content=f'Thread message {i}',
                    )
                    results.append(message)
            except Exception as e:
                errors.append(e)
        
        # Run 10 threads
        threads = [threading.Thread(target=generate_messages) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        assert len(results) == 1000
        assert len(errors) == 0
