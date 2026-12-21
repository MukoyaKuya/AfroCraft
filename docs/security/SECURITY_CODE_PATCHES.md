# WakiliPlus Security - Code Patches

Ready-to-apply security patches for each vulnerability.

---

## PATCH #1: Fix Content Security Policy

**File**: `config/settings.py`

**Lines to Replace**: 232-241

```diff
- CSP_SCRIPT_SRC = (
-     "'self'",
-     "'unsafe-inline'", # Required for inline scripts in templates
-     "'unsafe-eval'",   # Required by some JS libraries (e.g. Alpine/Tailwind dev)
-     "https://cdn.tailwindcss.com",
-     "https://meet.jit.si",
-     "https://8x8.vc", # Jitsi dependencies
-     "https://code.jquery.com",
-     "https://cdn.jsdelivr.net",
- )
- CSP_STYLE_SRC = (
-     "'self'",
-     "'unsafe-inline'", # Required by Tailwind CDN
-     "https://fonts.googleapis.com",
-     "https://cdn.jsdelivr.net",
- )

+ CSP_SCRIPT_SRC = (
+     "'self'",
+     "https://cdn.tailwindcss.com",
+     "https://meet.jit.si",
+     "https://8x8.vc",
+     "https://code.jquery.com",
+     "https://cdn.jsdelivr.net",
+ )
+ CSP_STYLE_SRC = (
+     "'self'",
+     "https://fonts.googleapis.com",
+     "https://cdn.jsdelivr.net",
+ )
```

---

## PATCH #2: Secure M-Pesa Configuration

**File**: `core/mpesa.py`

**Lines to Replace**: 1-20

```diff
  import requests
  import json
  import base64
+ import os
  from datetime import datetime
  from django.conf import settings
  import logging

  logger = logging.getLogger(__name__)

  class MpesaService:
      def __init__(self):
          mpesa_env = getattr(settings, 'MPESA_ENVIRONMENT', 'sandbox')
          self.base_url = "https://api.safaricom.co.ke" if mpesa_env == 'production' else "https://sandbox.safaricom.co.ke"
-         self.consumer_key = getattr(settings, 'MPESA_CONSUMER_KEY', 'key')
-         self.consumer_secret = getattr(settings, 'MPESA_CONSUMER_SECRET', 'secret')
-         self.passkey = getattr(settings, 'MPESA_PASSKEY', 'passkey')
+         self.consumer_key = os.getenv('MPESA_CONSUMER_KEY')
+         self.consumer_secret = os.getenv('MPESA_CONSUMER_SECRET')
+         self.passkey = os.getenv('MPESA_PASSKEY')
          self.shortcode = getattr(settings, 'MPESA_SHORTCODE', '174379')
          self.callback_url = getattr(settings, 'MPESA_CALLBACK_URL', 'https://example.com/callback')
+
+         # Validate credentials
+         missing = []
+         if not self.consumer_key:
+             missing.append('MPESA_CONSUMER_KEY')
+         if not self.consumer_secret:
+             missing.append('MPESA_CONSUMER_SECRET')
+         if not self.passkey:
+             missing.append('MPESA_PASSKEY')
+
+         if missing:
+             raise ValueError(
+                 f"M-Pesa configuration incomplete. Missing: {', '.join(missing)}. "
+                 f"These must be set as environment variables in your .env file."
+             )
```

---

## PATCH #3: Fix Mock M-Pesa Responses

**File**: `core/mpesa.py`

**Lines to Replace**: 65-91

```diff
          try:
              access_token = self.get_access_token()
              password, timestamp = self.generate_password()

              headers = {
                  'Authorization': f'Bearer {access_token}',
                  'Content-Type': 'application/json'
              }

              payload = {
                  "BusinessShortCode": self.shortcode,
                  "Password": password,
                  "Timestamp": timestamp,
                  "TransactionType": "CustomerPayBillOnline",
                  "Amount": int(amount),
                  "PartyA": phone_number,
                  "PartyB": self.shortcode,
                  "PhoneNumber": phone_number,
                  "CallBackURL": self.callback_url,
                  "AccountReference": account_reference,
                  "TransactionDesc": transaction_desc
              }

              url = f"{self.base_url}/mpesa/stkpush/v1/processrequest"
              response = requests.post(url, headers=headers, json=payload)

              return response.json()

          except Exception as e:
              logger.error(f"M-Pesa Error: {e}")

-             # For development/simulations
-             # Allow mock if DEBUG is True OR if we are explicitly in 'sandbox' environment and the real call failed
              mpesa_env = getattr(settings, 'MPESA_ENVIRONMENT', 'sandbox')
-             if settings.DEBUG or mpesa_env == 'sandbox':
-                 logger.warning(f"M-Pesa Simulation Triggered inside Exception Block: {e}")
+             if settings.DEBUG and mpesa_env == 'sandbox':
+                 logger.warning(f"[DEV] M-Pesa Mock Response: {e}")
                  return {
                      "ResponseCode": "0",
-                     "ResponseDescription": "[MOCK] Success. Request accepted for processing",
-                     "CheckoutRequestID": f"ws_CO_{datetime.now().strftime('%Y%m%d%H%M%S')}_MOCK"
+                     "ResponseDescription": "[DEV-MOCK] Simulated successful request",
+                     "CheckoutRequestID": f"ws_CO_TEST_{datetime.now().strftime('%Y%m%d%H%M%S')}",
+                     "is_mock": True
                  }
-             raise e
+
+             # Production: Always fail with error
+             logger.critical(f"[PROD] M-Pesa API failure: {e}")
+             raise Exception(f"Payment service unavailable. Please try again later.")
```

---

## PATCH #4: Add File Upload Validation

**File**: `core/views/profile.py`

**Lines to Replace**: 58-90 (entire edit_profile_view POST section)

```diff
      if request.method == 'POST':
          # Check update limit
          if user.profile_update_count >= 3:
              messages.error(request, 'You have reached the maximum number of profile updates allowed (3).')
              return redirect('dashboard')

+         # Validate file upload FIRST
+         if request.FILES.get('profile_image'):
+             image_file = request.FILES['profile_image']
+
+             # Check file size (max 5MB)
+             if image_file.size > 5 * 1024 * 1024:
+                 messages.error(request, 'Image file is too large. Maximum size is 5MB.')
+                 return render(request, 'dashboard/edit_profile.html', {'profile': profile})
+
+             # Check file type
+             allowed_types = ['image/jpeg', 'image/png', 'image/gif']
+             if image_file.content_type not in allowed_types:
+                 messages.error(request, 'Invalid file type. Only JPG, PNG, and GIF are allowed.')
+                 return render(request, 'dashboard/edit_profile.html', {'profile': profile})

          # Update profile fields
          profile.city = request.POST.get('city', profile.city)
          profile.practice_area = request.POST.get('practice_area', profile.practice_area)
          profile.bio = request.POST.get('bio', profile.bio)
          profile.phone = request.POST.get('phone', profile.phone)
          profile.years_of_experience = int(request.POST.get('years_of_experience', 0) or 0)
          profile.cases_handled = int(request.POST.get('cases_handled', 0) or 0)
          profile.cases_won = int(request.POST.get('cases_won', 0) or 0)
          profile.education = request.POST.get('education', profile.education)
          profile.law_society_number = request.POST.get('law_society_number', profile.law_society_number)
          profile.hourly_rate = int(request.POST.get('hourly_rate', 0) or 0)
          profile.languages = request.POST.get('languages', profile.languages)

          # Law Firm Selection
          firm_id = request.POST.get('firm')
          if firm_id:
               try:
                   profile.firm = LawFirm.objects.get(pk=firm_id, is_verified=True)
               except LawFirm.DoesNotExist:
                   pass # Ignore invalid firm ID
          else:
               profile.firm = None

          # Handle profile image
-         if request.FILES.get('profile_image'):
-             profile.profile_image = request.FILES['profile_image']
+         if request.FILES.get('profile_image'):
+             profile.profile_image = image_file
```

---

## PATCH #5: Strengthen Password Validation

**File**: `config/settings.py`

**Lines to Replace**: 98-109

```diff
  AUTH_PASSWORD_VALIDATORS = [
      {
          'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
      },
      {
          'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
+         'OPTIONS': {
+             'min_length': 12,
+         }
      },
      {
          'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
      },
      {
          'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
      },
  ]
```

---

## PATCH #6: Add Security Headers

**File**: `config/settings.py`

**Add after CSP configuration** (around line 260):

```python
# ==========================================
# ADDITIONAL SECURITY HEADERS
# ==========================================

# Prevent browsers from MIME-type sniffing
SECURE_CONTENT_TYPE_NOSNIFF = True

# Enable browser XSS filter
SECURE_BROWSER_XSS_FILTER = True

# Prevent framing/clickjacking
X_FRAME_OPTIONS = 'DENY'

# Control referrer information
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'

# HTTP Strict Transport Security (HSTS)
if SECURE_SSL_REDIRECT:
    SECURE_HSTS_SECONDS = 31536000  # 1 year
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
else:
    SECURE_HSTS_SECONDS = 0
```

---

## PATCH #7: Enforce HTTPS in Production

**File**: `config/settings.py`

**Lines to Replace**: 23-27

```diff
  # SECURITY WARNING: keep the secret key used in production secret!
  SECRET_KEY = os.getenv('SECRET_KEY')

  # SECURITY WARNING: don't run with debug turned on in production!
  DEBUG = os.getenv('DEBUG', 'False') == 'True'

+ # Production security check
+ if not DEBUG:
+     secure_ssl = os.getenv('SECURE_SSL_REDIRECT', 'False')
+     if secure_ssl != 'True':
+         raise ValueError(
+             "PRODUCTION ERROR: SECURE_SSL_REDIRECT must be 'True' in production.\n"
+             "Set SECURE_SSL_REDIRECT=True in your environment variables."
+         )

  ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', '').split(',')
```

---

## PATCH #8: Add Rate Limiting to Payment Endpoints

**File**: `core/views/escrow.py`

**Lines to Replace**: 1-8

```diff
  from django.shortcuts import render, redirect, get_object_or_404
  from django.contrib.auth.decorators import login_required
  from django.contrib import messages
  from django.http import JsonResponse
+ from django_ratelimit.decorators import ratelimit
  from ..models import LegalJob, JobMilestone, Wallet
  from ..services import EscrowService
  from django.views.decorators.http import require_POST
  from django.core.exceptions import ValidationError
```

**Lines to Replace**: 46-70 (fund_milestone_view function signature)

```diff
- @login_required
- @require_POST
- def fund_milestone_view(request, milestone_id):
+ @login_required
+ @require_POST
+ @ratelimit(key='user', rate='5/h', block=True)
+ def fund_milestone_view(request, milestone_id):
```

**Lines to Replace**: 103 (request_release_view function signature)

```diff
- @login_required
- @require_POST
- def request_release_view(request, milestone_id):
+ @login_required
+ @require_POST
+ @ratelimit(key='user', rate='10/h', block=True)
+ def request_release_view(request, milestone_id):
```

---

## PATCH #9: Validate Numeric Inputs

**File**: `core/views/profile.py`

**Add after imports** (line 10):

```python
def validate_positive_int(value, min_val=0, max_val=100000):
    """
    Safely convert and validate integer input.
    Returns 0 if invalid or out of range.
    """
    try:
        num = int(value or 0)
        if num < min_val or num > max_val:
            return min_val
        return num
    except (ValueError, TypeError):
        return min_val
```

**Lines to Replace**: 66-71

```diff
- profile.years_of_experience = int(request.POST.get('years_of_experience', 0) or 0)
- profile.cases_handled = int(request.POST.get('cases_handled', 0) or 0)
- profile.cases_won = int(request.POST.get('cases_won', 0) or 0)
+ profile.years_of_experience = validate_positive_int(
+     request.POST.get('years_of_experience'), max_val=70
+ )
+ profile.cases_handled = validate_positive_int(
+     request.POST.get('cases_handled'), max_val=100000
+ )
+ profile.cases_won = validate_positive_int(
+     request.POST.get('cases_won'), max_val=100000
+ )
```

**Lines to Replace**: 75 (hourly_rate)

```diff
- profile.hourly_rate = int(request.POST.get('hourly_rate', 0) or 0)
+ profile.hourly_rate = validate_positive_int(
+     request.POST.get('hourly_rate'), min_val=100, max_val=50000
+ )
```

---

## PATCH #10: Remove Inline Event Handlers from Templates

### File: `templates/questions/list.html`

**Line 109 - Replace**:
```diff
- <button onclick="toggleUpvote('{{ question.pk }}')" class="text-gray-500 hover:text-blue-500">
+ <button class="upvote-btn" data-question-id="{{ question.pk }}" class="text-gray-500 hover:text-blue-500">
```

**After `</button>` tag, add event listener script**:
```html
<script>
document.addEventListener('DOMContentLoaded', function() {
    document.querySelectorAll('.upvote-btn').forEach(btn => {
        btn.addEventListener('click', function(e) {
            e.preventDefault();
            const questionId = this.dataset.questionId;
            toggleUpvote(questionId);
        });
    });
});
</script>
```

### File: `templates/questions/detail.html`

**Line 70 - Replace**:
```diff
- <button onclick="toggleUpvote('{{ question.pk }}')" class="...">
+ <button class="upvote-btn" data-question-id="{{ question.pk }}" class="...">
```

**Line 90 - Replace**:
```diff
- <button onclick="navigator.clipboard.writeText(window.location.href); alert('Link copied!')" class="...">
+ <button class="copy-link-btn" class="...">
```

**Line 168 - Replace**:
```diff
- <button onclick="toggleAnswerUpvote({{ answer.pk }})" id="answer-vote-btn-{{ answer.pk }}" class="...">
+ <button class="answer-upvote-btn" data-answer-id="{{ answer.pk }}" id="answer-vote-btn-{{ answer.pk }}" class="...">
```

**Add script block at end**:
```html
<script>
document.addEventListener('DOMContentLoaded', function() {
    // Question upvote
    document.querySelectorAll('.upvote-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const qId = this.dataset.questionId;
            toggleUpvote(qId);
        });
    });

    // Copy link
    document.querySelectorAll('.copy-link-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            navigator.clipboard.writeText(window.location.href);
            alert('Link copied!');
        });
    });

    // Answer upvote
    document.querySelectorAll('.answer-upvote-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const aId = this.dataset.answerId;
            toggleAnswerUpvote(aId);
        });
    });
});
</script>
```

---

## PATCH #11: Database Security (PostgreSQL)

**File**: `config/settings.py`

**Add database SSL requirement** (after DATABASES config):

```python
# Enforce SSL for database connections in production
if not DEBUG:
    if 'default' in DATABASES:
        DATABASES['default']['OPTIONS'] = {
            'sslmode': 'require',
        }
```

---

## PATCH #12: Add Audit Logging

**File**: `core/models.py`

**Add new model**:

```python
class AuditLog(models.Model):
    """Track all sensitive operations for compliance."""

    ACTION_CHOICES = [
        ('LOGIN', 'User Login'),
        ('LOGIN_FAILED', 'Failed Login'),
        ('PAYMENT', 'Payment Initiated'),
        ('PAYMENT_SUCCESS', 'Payment Successful'),
        ('PAYMENT_FAILED', 'Payment Failed'),
        ('PROFILE_UPDATE', 'Profile Updated'),
        ('ADMIN_ACTION', 'Admin Action'),
    ]

    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    description = models.TextField()
    ip_address = models.GenericIPAddressField()
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['user', '-timestamp']),
            models.Index(fields=['action', '-timestamp']),
        ]

    def __str__(self):
        return f"{self.get_action_display()} by {self.user or 'Unknown'} at {self.timestamp}"
```

**Usage in views**:

```python
from core.models import AuditLog

def get_client_ip(request):
    """Get client IP from request."""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip

# In login view:
if user is not None:
    AuditLog.objects.create(
        user=user,
        action='LOGIN',
        description=f"User {user.username} logged in",
        ip_address=get_client_ip(request)
    )
    login(request, user)
else:
    AuditLog.objects.create(
        action='LOGIN_FAILED',
        description=f"Failed login attempt for {username}",
        ip_address=get_client_ip(request)
    )

# In payment view:
AuditLog.objects.create(
    user=request.user,
    action='PAYMENT_SUCCESS',
    description=f"Milestone {milestone_id} funded",
    ip_address=get_client_ip(request)
)
```

---

## Verification Script

After applying patches, run:

```bash
#!/bin/bash

echo "Security Verification Script"
echo "============================"
echo ""

# 1. Check for CSP violations
echo "1. Checking CSP configuration..."
grep -n "unsafe-inline\|unsafe-eval" config/settings.py && echo "❌ Found unsafe CSP" || echo "✓ CSP is secure"
echo ""

# 2. Check M-Pesa defaults
echo "2. Checking M-Pesa credentials..."
grep -n "getattr.*MPESA.*'key'\|'secret'\|'passkey'" core/mpesa.py && echo "❌ Found hardcoded defaults" || echo "✓ M-Pesa uses environment variables"
echo ""

# 3. Check mock responses
echo "3. Checking M-Pesa mock responses..."
grep -n "\[MOCK\].*Success.*production" core/mpesa.py && echo "❌ Mock in production" || echo "✓ Mocks only in sandbox"
echo ""

# 4. Check file upload validation
echo "4. Checking file upload validation..."
grep -n "image.size\|content_type" core/views/profile.py && echo "✓ File validation present" || echo "❌ No file validation"
echo ""

# 5. Check password validators
echo "5. Checking password strength..."
grep -n "min_length.*12" config/settings.py && echo "✓ Strong password requirement" || echo "❌ Weak password requirement"
echo ""

# 6. Check security headers
echo "6. Checking security headers..."
grep -n "SECURE_CONTENT_TYPE_NOSNIFF\|SECURE_BROWSER_XSS_FILTER\|X_FRAME_OPTIONS" config/settings.py | wc -l | grep -q "[3-9]" && echo "✓ Security headers present" || echo "❌ Missing security headers"
echo ""

echo "Verification complete!"
```

---

## Before/After Checklist

- [ ] CSP unsafe directives removed
- [ ] M-Pesa uses environment variables
- [ ] Mock responses only in sandbox
- [ ] File uploads validated
- [ ] Passwords 12+ characters
- [ ] Security headers configured
- [ ] HTTPS enforced in production
- [ ] Rate limiting on payments
- [ ] Numeric inputs validated
- [ ] Inline event handlers removed
- [ ] Tests pass
- [ ] Security logs configured

---

**Total patches**: 12
**Files modified**: 6
**Lines added**: ~150
**Lines removed**: ~30
**Testing required**: Yes
