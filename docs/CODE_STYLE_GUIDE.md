# Ujuzi.Space Code Style Guide

**Coding Standards and Conventions**

---

## 📜 Style Guide Overview

### Philosophy

1. **Consistency** - Follow established patterns
2. **Readability** - Code should be self-documenting
3. **Maintainability** - Easy to understand and modify
4. **Testability** - Code should be easy to test

---

## 🐍 Python Style

### Code Style

**Standard:** PEP 8

**Linting:** Ruff

**Formatting:** Black (optional)

### Imports

```python
# Standard library
import os
import sys
from datetime import datetime

# Third-party
from django.db import models
from django.conf import settings

# Local
from .models import User
from ..services import UserService
```

### Naming Conventions

| Type | Convention | Example |
|------|-----------|---------|
| **Classes** | PascalCase | `UserProfile`, `UserService` |
| **Functions** | snake_case | `get_user_profile`, `create_appointment` |
| **Variables** | snake_case | `user_profile`, `appointment_date` |
| **Constants** | UPPER_CASE | `MAX_RETRIES`, `DEFAULT_TIMEOUT` |
| **Models** | PascalCase | `CreatorProfile`, `Appointment` |
| **Fields** | snake_case | `first_name`, `created_at` |

### Function Length

- **Maximum:** 50 lines
- **Ideal:** < 20 lines
- **Complex functions:** Break into smaller functions

### Class Size

- **Maximum:** 500 lines
- **Ideal:** < 200 lines
- **Large classes:** Split into smaller classes

---

## 🗃️ Django Style

### Models

```python
class CreatorProfile(models.Model):
    """Profile for creators and freelancers with professional details."""
    
    class Skill(models.TextChoices):
        WEB_DEV = 'WEB_DEV', 'Web & App Development'
        GRAPHIC_DESIGN = 'GRAPHIC_DESIGN', 'Graphic & Brand Identity'
    
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='creator_profile',
        limit_choices_to=Q(role=User.Role.CREATOR),
    )
    
    profile_image = models.ImageField(
        upload_to='creators/profiles/',
        blank=True,
        null=True,
        help_text="Profile picture for the creator",
    )
    
    is_verified = models.BooleanField(
        default=False,
        help_text="Whether the creator's credentials have been verified",
    )
    
    rating = models.FloatField(
        default=2.0,
        help_text="Average rating from client reviews (0-5)",
    )
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['city', 'skill_category'], name='creator_city_practice_idx'),
            models.Index(fields=['is_verified', '-rating'], name='creator_verified_rating_idx'),
        ]
    
    def __str__(self):
        return f"{self.user.get_full_name()} - {self.city}"
    
    @property
    def is_currently_sponsored(self):
        return self.is_sponsored and self.sponsorship_expiry > timezone.now()
```

### Services

```python
class AppointmentService:
    """Service layer for appointment operations."""
    
    @staticmethod
    def create_appointment(client, creator, date, time, message):
        """Create a new appointment."""
        # Validate inputs
        if client.role != User.Role.CLIENT:
            raise ValueError("Only clients can book appointments")
        
        if not creator.is_verified:
            raise ValueError("Creator must be verified")
        
        # Create appointment
        appointment = Appointment.objects.create(
            client=client,
            creator=creator,
            date=date,
            time=time,
            message=message,
        )
        
        return appointment
    
    @staticmethod
    def cancel_appointment(appointment, reason):
        """Cancel an appointment."""
        if appointment.status != Appointment.Status.PENDING:
            raise ValueError("Only pending appointments can be cancelled")
        
        appointment.status = Appointment.Status.CANCELLED
        appointment.cancellation_reason = reason
        appointment.save()
        
        return appointment
```

### Views

```python
@login_required
@require_http_methods(["GET", "POST"])
def appointment_create(request):
    """Create a new appointment."""
    if request.method == "POST":
        form = AppointmentForm(request.POST)
        if form.is_valid():
            try:
                appointment = AppointmentService.create_appointment(
                    client=request.user,
                    creator=form.cleaned_data['creator'],
                    date=form.cleaned_data['date'],
                    time=form.cleaned_data['time'],
                    message=form.cleaned_data['message'],
                )
                messages.success(request, "Appointment created successfully")
                return redirect('appointment_detail', pk=appointment.pk)
            except ValueError as e:
                messages.error(request, str(e))
    else:
        form = AppointmentForm()
    
    return render(request, 'bookings/appointment_form.html', {
        'form': form,
    })
```

### Selectors

```python
def get_creators_by_skill(skill_category, county=None):
    """Get verified creators in a skill category with optimized queries."""
    query = CreatorProfile.objects.filter(
        skill_category=skill_category,
        is_verified=True,
    ).select_related('user').order_by('-rating')
    
    if county:
        query = query.filter(city=county)
    
    return query
```

---

## 📝 Documentation Style

### Docstrings

```python
def get_user_profile(user_id):
    """
    Get user profile by ID.
    
    Args:
        user_id: User ID
        
    Returns:
        User object with profile
        
    Raises:
        User.DoesNotExist: If user not found
    """
    return User.objects.get(pk=user_id)
```

### Comments

```python
# Good comment: Explains why
# Use Redis cache to reduce database load for frequently accessed data
cache.set(f'creator_{creator_id}', data, timeout=300)

# Bad comment: Explains what (code should be self-documenting)
# Set cache with timeout of 300 seconds  # REDUNDANT
```

---

## 🧪 Testing Style

### Test Naming

```python
def test_user_registration_success():
    """Test successful user registration."""
    pass

def test_user_registration_duplicate_email():
    """Test registration with duplicate email."""
    pass

def test_appointment_booking_flow():
    """Test complete appointment booking flow."""
    pass
```

### Test Structure

```python
def test_user_registration_success():
    # Arrange
    client = Client()
    user_data = {
        'username': 'testuser',
        'email': 'test@example.com',
        'password': 'StrongPass123!',
        'password_confirm': 'StrongPass123!',
    }
    
    # Act
    response = client.post(reverse('client_register'), user_data)
    
    # Assert
    assert response.status_code == 302
    assert User.objects.filter(email='test@example.com').exists()
    assert len(mail.outbox) == 1
```

---

## 📁 File Organization

### App Structure

```
app_name/
├── models.py            # Django models
├── schemas.py           # Pydantic schemas (if API)
├── services.py          # Business logic
├── selectors.py         # Query optimization
├── views.py             # Web views
├── urls.py              # App URLs
├── admin.py             # Django admin
├── signals.py           # Signal handlers
├── tests/               # Test files
│   ├── __init__.py
│   ├── test_models.py
│   ├── test_services.py
│   ├── test_views.py
│   └── test_api.py
└── migrations/          # Database migrations
```

### Service Organization

```
services/
├── __init__.py
├── appointments.py      # Appointment services
├── availability.py      # Availability services
└── signal_handlers.py   # Signal handlers
```

---

## 🔄 Git Workflow

### Branch Naming

| Type | Format | Example |
|------|--------|---------|
| **Feature** | `feature/description` | `feature/appointment-booking` |
| **Bugfix** | `fix/description` | `fix/payment-callback` |
| **Refactor** | `refactor/description` | `refactor/user-model` |
| **Documentation** | `docs/description` | `docs/api-reference` |

### Commit Messages

```
type(scope): description

type: feat, fix, refactor, docs, style, test, chore, perf, ci, build, revert
scope: app name or component (e.g., bookings, api, users)
```

**Examples:**
- `feat(bookings): add appointment rescheduling`
- `fix(api): handle rate limit errors`
- `refactor(users): extract user service`
- `docs: update developer onboarding guide`

---

## 🛠️ Tools

### Linting

```bash
# Ruff (Python linter)
ruff check .

# Type checking (scope used by the quality gate)
mypy api common

# Django checks
python manage.py check
```

### Formatting

```bash
# Black (optional)
black .

# isort (imports)
isort .
```

### Testing

```bash
# Run tests
python manage.py test

# Run with coverage
coverage run manage.py test
coverage report
coverage html
```

---

## 📚 Related Documentation

- [Developer Onboarding](DEVELOPER_ONBOARDING.md) - Getting started guide
- [Architecture Decision Records](ADR.md) - Key architectural decisions
- [Refactoring Guide](REFACTORING_GUIDE.md) - Code improvement procedures

---

**Version:** 1.0.0  
**Last Updated:** January 2026  
**Maintained By:** Ujuzi.Space Engineering Team
