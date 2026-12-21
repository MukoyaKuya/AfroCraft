# Sponsored/Featured Advocates (ADVERTISEMENT FEATURE)

## Overview

Allow advocates to pay for premium placement in the first two rows of the lawyer directory always.

## Business Model

- Weekly sponsorship: KES 500-1,000
- Monthly sponsorship: KES 1,500-3,000
- Premium tier: Additional homepage banner placement

## Technical Implementation

### 1. Database Changes

Add to `LawyerProfile` model:

```python
is_sponsored = models.BooleanField(default=False)
sponsorship_tier = models.CharField(max_length=20, choices=[...], null=True)
sponsorship_started_at = models.DateTimeField(null=True)
sponsorship_expires_at = models.DateTimeField(null=True)
```

### 2. Directory Query Update

```python
lawyers = LawyerProfile.objects.annotate(
    is_active_sponsor=Case(
        When(is_sponsored=True, sponsorship_expires_at__gt=now(), then=1),
        default=0
    )
).order_by('-is_active_sponsor', '-is_verified', '-rating')
```

### 3. Payment Flow

- Reuse existing M-Pesa STK Push
- Create `Sponsorship` model to track payments
- Auto-expire via management command or Celery task

### 4. UI Changes

- Add "Sponsored" badge on lawyer cards
- Advocate dashboard: "Promote My Profile" section
- Admin: Manage sponsorships manually

## Priority

Medium - Post-MVP monetization feature
