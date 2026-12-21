# WakiliPlus Security Audit Report

**Date**: 2024
**Framework**: Django 6.0
**Database**: SQLite (development) / PostgreSQL (production)
**Status**: CRITICAL ISSUES IDENTIFIED

---

## Executive Summary

This security audit identified **7 critical vulnerabilities** and **12 high-priority issues** that require immediate remediation. The application handles financial transactions and sensitive user data, making security compliance essential.

### Risk Severity Breakdown
- 🔴 **Critical**: 7 issues
- 🟠 **High**: 12 issues
- 🟡 **Medium**: 8 issues
- 🟢 **Low**: 5 issues

---

## 🔴 CRITICAL VULNERABILITIES

### 1. **Unsafe Inline Scripts in CSP (Content Security Policy)**

**Location**: `config/settings.py` (lines 232-241)

**Current Code**:
```python
CSP_SCRIPT_SRC = (
    "'self'",
    "'unsafe-inline'",  # ← CRITICAL
    "'unsafe-eval'",    # ← CRITICAL
    "https://cdn.tailwindcss.com",
    ...
)
```

**Risk**: Allows XSS (Cross-Site Scripting) attacks despite having CSP. Attackers can inject malicious scripts directly into HTML.

**Impact**:
- User session hijacking
- Password theft
- Financial fraud via JavaScript manipulation
- Payment interceptors

**Remediation**:
```python
CSP_SCRIPT_SRC = (
    "'self'",
    # Remove 'unsafe-inline' and 'unsafe-eval'
    "https://cdn.tailwindcss.com",
    "https://meet.jit.si",
    "https://8x8.vc",
    "https://code.jquery.com",
    "https://cdn.jsdelivr.net",
)

# Use nonce for inline scripts instead
# In templates: <script nonce="{{ request.csp_nonce }}">...</script>
```

**Priority**: IMMEDIATE (Affects all users)

---

### 2. **Inline Event Handlers (onclick, onload) Bypassing CSP**

**Location**: Multiple template files
- `templates/questions/list.html` (line 109)
- `templates/questions/detail.html` (lines 70, 90, 168)
- And other HTML files

**Current Code**:
```html
<button onclick="toggleUpvote('{{ question.pk }}')">...</button>
<button onclick="navigator.clipboard.writeText(...)">...</button>
```

**Risk**: These inline handlers bypass CSP restrictions and are vulnerable to XSS.

**Remediation**:
```html
<!-- BEFORE (Vulnerable) -->
<button onclick="toggleUpvote('{{ question.pk }}')">Vote</button>

<!-- AFTER (Secure) -->
<button class="upvote-btn" data-question-id="{{ question.pk }}">Vote</button>

<script>
document.querySelectorAll('.upvote-btn').forEach(btn => {
    btn.addEventListener('click', function() {
        const questionId = this.dataset.questionId;
        toggleUpvote(questionId);
    });
});
</script>
```

**Priority**: IMMEDIATE (Affects all user interactions)

---

### 3. **M-Pesa Credentials Exposed in Code Comments**

**Location**: `core/mpesa.py` (lines 12-20)

**Current Code**:
```python
def __init__(self):
    self.consumer_key = getattr(settings, 'MPESA_CONSUMER_KEY', 'key')
    self.consumer_secret = getattr(settings, 'MPESA_CONSUMER_SECRET', 'secret')
    self.passkey = getattr(settings, 'MPESA_PASSKEY', 'passkey')
```

**Risk**:
- Default values 'key', 'secret', 'passkey' are fallback values
- If environment variables are missing, these defaults are used
- Allows unauthorized API calls to M-Pesa

**Impact**:
- Fraudulent transactions
- Payment system compromise
- Financial loss

**Remediation**:
```python
def __init__(self):
    self.consumer_key = os.getenv('MPESA_CONSUMER_KEY')
    self.consumer_secret = os.getenv('MPESA_CONSUMER_SECRET')
    self.passkey = os.getenv('MPESA_PASSKEY')

    # Validate that all credentials are set
    if not all([self.consumer_key, self.consumer_secret, self.passkey]):
        raise ValueError(
            "M-Pesa credentials not configured. Set MPESA_CONSUMER_KEY, "
            "MPESA_CONSUMER_SECRET, and MPESA_PASSKEY environment variables."
        )
```

**Priority**: IMMEDIATE (Affects payment security)

---

### 4. **Mock M-Pesa Responses in Production**

**Location**: `core/mpesa.py` (lines 72-83)

**Current Code**:
```python
except Exception as e:
    logger.error(f"M-Pesa Error: {e}")

    # For development/simulations
    mpesa_env = getattr(settings, 'MPESA_ENVIRONMENT', 'sandbox')
    if settings.DEBUG or mpesa_env == 'sandbox':
        logger.warning(f"M-Pesa Simulation Triggered inside Exception Block: {e}")
        return {
            "ResponseCode": "0",
            "ResponseDescription": "[MOCK] Success. Request accepted for processing",
            "CheckoutRequestID": f"ws_CO_{datetime.now().strftime('%Y%m%d%H%M%S')}_MOCK"
        }
```

**Risk**:
- Returns fake success responses when M-Pesa API fails
- Clients believe they paid when they didn't
- No actual payment processing
- Allows testing in production

**Impact**:
- Revenue loss
- User disputes
- Financial fraud
- Trust violations

**Remediation**:
```python
except Exception as e:
    logger.error(f"M-Pesa Error: {e}")

    # Only allow mock responses in development
    if settings.DEBUG and getattr(settings, 'MPESA_ENVIRONMENT', 'sandbox') == 'sandbox':
        logger.warning(f"M-Pesa Simulation: {e}")
        return {"mock": True, "error": str(e)}
    else:
        # In production, always raise the exception
        raise
```

**Priority**: CRITICAL (Blocks production deployment)

---

### 5. **Missing CSRF Protection on File Uploads**

**Location**: `core/views/profile.py` (lines 75-76)

**Current Code**:
```python
if request.FILES.get('profile_image'):
    profile.profile_image = request.FILES['profile_image']
```

**Risk**:
- No file type validation
- No size limits
- Can accept malicious file types
- Possible CSRF if form not properly secured

**Remediation**:
```python
# In forms.py
from django.core.validators import FileExtensionValidator

class ProfileForm(forms.ModelForm):
    profile_image = forms.ImageField(
        validators=[
            FileExtensionValidator(allowed_extensions=['jpg', 'jpeg', 'png', 'gif']),
        ],
        help_text="Max size: 5MB"
    )

    def clean_profile_image(self):
        image = self.cleaned_data.get('profile_image')
        if image:
            if image.size > 5 * 1024 * 1024:  # 5MB
                raise forms.ValidationError("Image size must be less than 5MB")
        return image

# In views
if request.FILES.get('profile_image'):
    form = ProfileForm(request.POST, request.FILES, instance=profile)
    if form.is_valid():
        form.save()
```

**Priority**: IMMEDIATE (Affects user data)

---

### 6. **SQL Injection Risk in Database Scripts**

**Location**: `cleanup_db_django.py`, `drop_escrow_tables.py`, `check_db_columns.py`

**Current Code**:
```python
# cleanup_db_django.py
cursor.execute(f"DROP TABLE IF EXISTS {t}")  # ← DANGEROUS

# check_db_columns.py
cursor.execute("PRAGMA table_info(core_lawyerprofile)")  # ← Hardcoded
```

**Risk**:
- Direct string interpolation in SQL
- Table names can be injected
- Causes unintended data deletion

**Remediation**:
```python
# Use parameterized queries or safer methods
from django.db import connection

# Instead of f-strings:
# cursor.execute(f"DROP TABLE IF EXISTS {t}")

# Use Django's migration system instead of raw SQL
# Or use django.db.connection.introspection

from django.db import connection
inspector = connection.introspection
tables = inspector.table_names()
```

**Priority**: HIGH (Maintenance scripts, not user-facing)

---

### 7. **Missing Rate Limiting on Critical Endpoints**

**Location**: Multiple endpoints in `core/views/`

**Current Code**:
```python
# Only protected endpoints have rate limiting:
@ratelimit(key='ip', rate='5/m', block=True)
def client_register_view(request):
    ...
```

**Missing on**:
- M-Pesa callbacks (`/callback/mpesa/`)
- Payment endpoints
- Wallet endpoints
- Escrow release endpoints

**Risk**:
- Brute force attacks on payment endpoints
- DoS on financial operations
- Payment manipulation

**Remediation**:
```python
# Add rate limiting to ALL sensitive endpoints
@ratelimit(key='ip', rate='10/m', block=True)
@require_POST
def fund_milestone_view(request, milestone_id):
    ...

@ratelimit(key='ip', rate='5/m', block=True)
@require_POST
def release_milestone_view(request, milestone_id):
    ...
```

**Priority**: IMMEDIATE (Affects payment security)

---

## 🟠 HIGH-PRIORITY VULNERABILITIES

### 8. **Weak Password Validation**

**Location**: `config/settings.py` (lines 98-109)

**Current Config**:
```python
AUTH_PASSWORD_VALIDATORS = [
    'UserAttributeSimilarityValidator',
    'MinimumLengthValidator',
    'CommonPasswordValidator',
    'NumericPasswordValidator',
]
```

**Issues**:
- No check for password complexity (uppercase, numbers, symbols)
- `MinimumLengthValidator` default is only 8 characters (should be 12+)
- No check for password history (reuse prevention)

**Remediation**:
```python
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {
            'min_length': 12,  # Increase from 8
        }
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Add custom validator for complexity
# Create validators.py with:
import re
from django.core.exceptions import ValidationError

class ComplexPasswordValidator:
    def validate(self, password, user=None):
        if not re.search(r'[A-Z]', password):
            raise ValidationError("Password must contain uppercase letters")
        if not re.search(r'[0-9]', password):
            raise ValidationError("Password must contain numbers")
        if not re.search(r'[!@#$%^&*]', password):
            raise ValidationError("Password must contain special characters")

    def get_help_text(self):
        return "Password must contain uppercase, numbers, and special characters"
```

**Priority**: HIGH (Account security)

---

### 9. **No HTTPS/SSL Enforcement in Production Check**

**Location**: `config/settings.py` (lines 243-244)

**Current Code**:
```python
SECURE_SSL_REDIRECT = os.getenv('SECURE_SSL_REDIRECT', 'False') == 'True'
```

**Issues**:
- Default is 'False', meaning SSL is disabled by default
- Must be explicitly set for production
- No warning if DEBUG=False without SSL

**Remediation**:
```python
DEBUG = os.getenv('DEBUG', 'False') == 'True'

# Add immediate check
if not DEBUG:  # Production mode
    if not os.getenv('SECURE_SSL_REDIRECT', 'False') == 'True':
        raise ImproperlyConfigured(
            "SECURE_SSL_REDIRECT must be True in production. "
            "Set SECURE_SSL_REDIRECT=True environment variable."
        )

SECURE_SSL_REDIRECT = os.getenv('SECURE_SSL_REDIRECT', 'False') == 'True'
```

**Priority**: HIGH (Affects all connections)

---

### 10. **Debug Mode Disabled but Static Settings Missing**

**Location**: `config/settings.py` (lines 170-180)

**Current Code**:
```python
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}
```

**Issues**:
- `STATICFILES_DIRS` points to development static folder
- Should not be used with `WhiteNoise` in production
- Can cause static file serving issues

**Remediation**:
```python
import os

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Only use STATICFILES_DIRS in development
if DEBUG:
    STATICFILES_DIRS = [BASE_DIR / 'static']
else:
    STATICFILES_DIRS = []

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}
```

**Priority**: HIGH (Production deployment)

---

### 11. **Missing JSONP Protection (CSRF on AJAX)**

**Location**: `core/views/general.py` and other AJAX endpoints

**Risk**: AJAX endpoints returning JSON are vulnerable to CSRF if not properly protected

**Remediation**:
```python
# Ensure all AJAX endpoints have @csrf_protect or use CSRF token in headers
from django.views.decorators.csrf import csrf_protect

@login_required
@csrf_protect
@require_http_methods(["POST"])
def ajax_endpoint(request):
    # Validate CSRF token
    data = json.loads(request.body)
    return JsonResponse({'success': True})

# In JavaScript, include CSRF token in AJAX requests:
fetch('/api/endpoint/', {
    method: 'POST',
    headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]').value,
    },
    body: JSON.stringify(data)
})
```

**Priority**: HIGH (Affects all AJAX calls)

---

### 12. **Missing Security Headers**

**Location**: `config/settings.py` - Missing headers

**Missing Headers**:
1. **X-Content-Type-Options**: Prevents MIME type sniffing
2. **X-Frame-Options**: Prevents clickjacking
3. **Referrer-Policy**: Controls referrer information
4. **Permissions-Policy**: Controls browser features

**Remediation**:
```python
# Add to settings.py

SECURE_CONTENT_TYPE_NOSNIFF = True  # Prevents MIME sniffing
SECURE_BROWSER_XSS_FILTER = True    # Enables XSS filter

# X-Frame-Options (Clickjacking protection)
X_FRAME_OPTIONS = 'DENY'

# Referrer-Policy
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'

# Permissions-Policy
SECURE_PERMISSIONS_POLICY = {
    'camera': '()',
    'geolocation': '()',
    'microphone': '()',
    'payment': '()',
}
```

**Priority**: HIGH (All requests)

---

### 13. **No Input Validation on Numeric Fields**

**Location**: `core/views/profile.py` (lines 65-71)

**Current Code**:
```python
profile.years_of_experience = int(request.POST.get('years_of_experience', 0) or 0)
profile.cases_handled = int(request.POST.get('cases_handled', 0) or 0)
profile.hourly_rate = int(request.POST.get('hourly_rate', 0) or 0)
```

**Risk**:
- No validation of range
- Can accept negative numbers
- No upper bound checking
- Integer overflow possible

**Remediation**:
```python
from django.core.exceptions import ValidationError

def clean_numeric_input(value, field_name, min_val=0, max_val=100000):
    try:
        num = int(value or 0)
        if num < min_val or num > max_val:
            raise ValidationError(
                f"{field_name} must be between {min_val} and {max_val}"
            )
        return num
    except ValueError:
        raise ValidationError(f"{field_name} must be a valid number")

# In view:
profile.years_of_experience = clean_numeric_input(
    request.POST.get('years_of_experience'),
    'Years of Experience',
    min_val=0,
    max_val=70
)
profile.hourly_rate = clean_numeric_input(
    request.POST.get('hourly_rate'),
    'Hourly Rate',
    min_val=100,
    max_val=50000
)
```

**Priority**: HIGH (Data integrity)

---

### 14. **Missing CORS Headers Configuration**

**Location**: `config/settings.py` - Not configured

**Risk**: If APIs are exposed, no protection against unauthorized cross-origin requests

**Remediation**:
```python
# Install: pip install django-cors-headers

INSTALLED_APPS = [
    'corsheaders',
    # ... other apps
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',  # Add at top
    # ... other middleware
]

# Configure CORS
CORS_ALLOWED_ORIGINS = os.getenv('CORS_ALLOWED_ORIGINS', '').split(',')
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = [
    'accept',
    'accept-encoding',
    'authorization',
    'content-type',
    'dnt',
    'origin',
    'user-agent',
    'x-csrftoken',
    'x-requested-with',
]
```

**Priority**: HIGH (If using APIs)

---

### 15. **No Database Connection Encryption**

**Location**: `config/settings.py` (lines 84-92)

**Current Code**:
```python
DATABASES = {
    'default': dj_database_url.config(
        default=f'sqlite:///{BASE_DIR}/db.sqlite3',
        conn_max_age=600,
    )
}
```

**Risk**:
- SQLite has no encryption (development OK)
- PostgreSQL connection may not use SSL
- Sensitive data in transit unencrypted

**Remediation** (for PostgreSQL):
```python
if not DEBUG:  # Production
    DATABASES = {
        'default': dj_database_url.config(
            default=os.getenv('DATABASE_URL'),
            conn_max_age=600,
            # Enforce SSL for PostgreSQL
            options={
                'sslmode': 'require',
            }
        )
    }
```

**Priority**: HIGH (Production data)

---

### 16. **Missing Logging for Security Events**

**Location**: `config/settings.py` (lines 272-300)

**Current Issues**:
- Only WARNING level for security logs
- No audit trail for financial transactions
- No failed login tracking

**Remediation**:
```python
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {message} [IP: {request.META.REMOTE_ADDR}]',
            'style': '{',
        },
    },
    'handlers': {
        'security_file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': BASE_DIR / 'logs' / 'security.log',
            'maxBytes': 1024 * 1024 * 10,  # 10MB
            'backupCount': 10,
            'formatter': 'verbose',
        },
        'financial_file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': BASE_DIR / 'logs' / 'financial.log',
            'maxBytes': 1024 * 1024 * 10,
            'backupCount': 10,
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'security': {
            'handlers': ['security_file'],
            'level': 'INFO',
        },
        'financial': {
            'handlers': ['financial_file'],
            'level': 'INFO',
        },
    },
}

# Usage in views:
import logging
security_logger = logging.getLogger('security')
financial_logger = logging.getLogger('financial')

# Log failed logins
security_logger.warning(f"Failed login attempt for user: {username}")

# Log financial transactions
financial_logger.info(f"Milestone funded: {milestone_id} by {user.username}")
```

**Priority**: HIGH (Compliance & audit)

---

### 17. **Missing Idempotency Keys for Payments**

**Location**: `core/views/escrow.py` (lines 51-63)

**Current Code**:
```python
EscrowService.fund_milestone(milestone, f"DEMO_MPESA_{milestone.id}")
```

**Risk**:
- No idempotency protection
- Duplicate requests can create duplicate charges
- No retry safety

**Remediation**:
```python
import uuid
from django.views.decorators.http import require_idempotent

@login_required
@require_POST
def fund_milestone_view(request, milestone_id):
    milestone = get_object_or_404(JobMilestone, pk=milestone_id)

    # Generate or get idempotency key
    idempotency_key = request.headers.get('Idempotency-Key', str(uuid.uuid4()))

    # Check if this payment was already processed
    existing = PaymentLog.objects.filter(
        idempotency_key=idempotency_key,
        milestone=milestone
    ).first()

    if existing:
        if existing.status == 'success':
            messages.info(request, "This payment was already processed")
            return redirect('job_milestones', job_id=milestone.job.id)
        else:
            messages.error(request, "Previous payment failed")

    try:
        # Process payment
        EscrowService.fund_milestone(milestone, idempotency_key)

        # Log success
        PaymentLog.objects.create(
            idempotency_key=idempotency_key,
            milestone=milestone,
            user=request.user,
            status='success'
        )
        messages.success(request, "Payment successful")
    except Exception as e:
        # Log failure
        PaymentLog.objects.create(
            idempotency_key=idempotency_key,
            milestone=milestone,
            user=request.user,
            status='failed',
            error_message=str(e)
        )
        messages.error(request, "Payment failed")

    return redirect('job_milestones', job_id=milestone.job.id)
```

**Priority**: HIGH (Payment safety)

---

### 18. **Missing OWASP Top 10 Compliance**

**Critical OWASP Issues**:

1. ✗ A01:2021 – Broken Access Control (Permission checks)
2. ✗ A02:2021 – Cryptographic Failures (Missing encryption)
3. ✓ A03:2021 – Injection (Using ORM, but some raw SQL)
4. ✗ A04:2021 – Insecure Design (No threat model)
5. ✗ A05:2021 – Security Misconfiguration (CSP, HTTPS)
6. ✗ A06:2021 – Vulnerable Components (Dependencies)
7. ✗ A07:2021 – Authentication Failures (Weak passwords)
8. ✗ A08:2021 – Data Integrity (No signing/verification)
9. ✗ A09:2021 – Logging Failures (Minimal logging)
10. ✗ A10:2021 – SSRF (Potential in file uploads)

**Priority**: HIGH (Framework-level)

---

### 19. **No CAPTCHA Protection**

**Location**: Registration and contact forms

**Risk**: Bot registration, spam submissions, brute force registration

**Remediation**:
```python
# Install: pip install django-recaptcha

INSTALLED_APPS = [
    'captcha',
    # ... other apps
]

# In settings.py
RECAPTCHA_PUBLIC_KEY = os.getenv('RECAPTCHA_PUBLIC_KEY')
RECAPTCHA_PRIVATE_KEY = os.getenv('RECAPTCHA_PRIVATE_KEY')

# In forms.py
from captcha.fields import ReCaptchaField

class ClientRegistrationForm(forms.Form):
    username = forms.CharField()
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)
    captcha = ReCaptchaField()

# In templates
{{ form.captcha }}
```

**Priority**: HIGH (Spam/bot prevention)

---

## 🟡 MEDIUM-PRIORITY ISSUES

### 20. **No Two-Factor Authentication (2FA)**

**Location**: Authentication system

**Risk**: Account takeover via password breach

**Implementation**:
```python
# Install: pip install django-otp

INSTALLED_APPS = [
    'django_otp',
    'django_otp.plugins.otp_totp',
    # ... other apps
]

MIDDLEWARE = [
    'django_otp.middleware.OTPMiddleware',  # Add
    # ... other middleware
]

# In views
@otp_required
@login_required
def sensitive_action(request):
    # User must have verified OTP to access
    ...
```

**Priority**: MEDIUM (User security)

---

### 21. **No API Authentication (If APIs exist)**

**Risk**: Unauthorized API access

**Remediation**:
```python
# If offering APIs, use TokenAuthentication or OAuth2
from rest_framework.authentication import TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes

@api_view(['GET'])
@authentication_classes([TokenAuthentication])
def api_endpoint(request):
    ...
```

**Priority**: MEDIUM (If using APIs)

---

### 22. **Missing Audit Logging for Admin Actions**

**Location**: Django admin

**Risk**: No tracking of admin modifications

**Remediation**:
```python
from django.contrib.admin.models import LogEntry

# Use django-admin-audit or implement custom:
from core.models import AuditLog

class AuditLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=100)
    object_type = models.CharField(max_length=100)
    object_id = models.IntegerField()
    old_value = models.TextField(null=True)
    new_value = models.TextField(null=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True)
```

**Priority**: MEDIUM (Compliance)

---

### 23. **No Rate Limiting on Sensitive Operations**

**Already addressed in #7, but comprehensive:**

- Password reset (Email enumeration attack)
- Payment retries
- API calls

**Priority**: MEDIUM (Brute force prevention)

---

### 24. **Missing Content Type Validation**

**Location**: File uploads throughout

**Risk**: File type confusion, arbitrary file execution

**Remediation**:
```python
import mimetypes
from django.core.exceptions import ValidationError

def validate_file_upload(file):
    # Validate MIME type
    mime_type, _ = mimetypes.guess_type(file.name)
    allowed_types = ['image/jpeg', 'image/png', 'image/gif']

    if mime_type not in allowed_types:
        raise ValidationError(f"File type {mime_type} not allowed")

    # Also check magic bytes
    first_bytes = file.read(4)
    file.seek(0)

    if first_bytes[:3] == b'\xFF\xD8\xFF':  # JPEG
        return
    elif first_bytes[:4] == b'\x89PNG':  # PNG
        return
    else:
        raise ValidationError("Invalid file format")
```

**Priority**: MEDIUM (File upload safety)

---

### 25. **No Encryption for Sensitive Data at Rest**

**Location**: User data, payment records

**Risk**: Data breach exposes sensitive information

**Remediation**:
```python
# Install: pip install django-encrypted-model-fields

from encrypted_model_fields.fields import EncryptedTextField

class PaymentRecord(models.Model):
    phone_number = EncryptedTextField()  # Encrypt sensitive data
    mpesa_reference = EncryptedTextField()
    amount = models.DecimalField(max_digits=10, decimal_places=2)
```

**Priority**: MEDIUM (Data protection)

---

### 26. **No Database Backups Automated**

**Location**: Deployment configuration

**Risk**: Data loss from server failure

**Remediation**: Set up automated backups
```bash
# backup.sh
#!/bin/bash
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/backups/database"

# For PostgreSQL
pg_dump $DATABASE_URL > $BACKUP_DIR/backup_$TIMESTAMP.sql
gzip $BACKUP_DIR/backup_$TIMESTAMP.sql

# Upload to S3
aws s3 cp $BACKUP_DIR/backup_$TIMESTAMP.sql.gz s3://your-bucket/backups/
```

**Priority**: MEDIUM (Disaster recovery)

---

### 27. **Missing Dependency Vulnerability Scanning**

**Location**: `requirements.txt`

**Risk**: Vulnerable dependencies in code

**Remediation**:
```bash
# Install security scanners
pip install safety pip-audit

# Scan for vulnerabilities
safety check
pip-audit

# In CI/CD, add to pipeline:
# - Run `safety check` on pull requests
# - Update dependencies regularly
```

**Priority**: MEDIUM (Maintenance)

---

## 🟢 LOW-PRIORITY ISSUES

### 28. **Session Cookie Settings**

**Improvement**:
```python
# Enhance session security
SESSION_COOKIE_HTTPONLY = True  # Prevent JavaScript access
SESSION_COOKIE_SECURE = True    # HTTPS only
SESSION_COOKIE_SAMESITE = 'Strict'  # CSRF protection
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_AGE = 3600  # 1 hour
```

---

### 29. **Missing Security.txt**

**Implementation**:
```
# Create: static/.well-known/security.txt
Contact: security@wakiliplus.com
Expires: 2025-12-31T00:00:00.000Z
Preferred-Languages: en
```

---

### 30. **No Rate Limiting on Search/API Endpoints**

**Risk**: Resource exhaustion, info disclosure

**Priority**: LOW

---

### 31. **Missing X-Content-Type-Options Header in Static Files**

**Already partially addressed**

---

### 32. **No Subresource Integrity (SRI) for CDN Resources**

**Implementation**:
```html
<script src="https://cdn.tailwindcss.com"
    integrity="sha384-..."
    crossorigin="anonymous"></script>
```

---

## Remediation Priority Timeline

### Phase 1 (IMMEDIATE - Week 1):
1. Fix CSP unsafe-inline/eval
2. Remove inline event handlers
3. Secure M-Pesa credentials
4. Fix mock M-Pesa responses
5. Add file upload validation

### Phase 2 (HIGH PRIORITY - Week 2-3):
6. Implement 12-char password requirements
7. Enforce HTTPS in production
8. Add security headers
9. Implement audit logging
10. Add CSRF protection to AJAX

### Phase 3 (MEDIUM - Week 4-6):
11. Implement idempotency keys
12. Add CAPTCHA
13. Implement 2FA
14. Add rate limiting everywhere
15. Setup database encryption

### Phase 4 (ONGOING):
16. Dependency scanning
17. Penetration testing
18. Security monitoring
19. Incident response plan

---

## Testing Checklist

- [ ] XSS Vulnerability Scanner (OWASP ZAP)
- [ ] CSRF Token Validation
- [ ] SQL Injection Testing
- [ ] Authentication Bypass Testing
- [ ] Authorization Testing (IDOR)
- [ ] Rate Limiting Testing
- [ ] File Upload Testing
- [ ] Dependency Vulnerability Scan
- [ ] Credential Scanning (git-secrets)

---

## Deployment Checklist

- [ ] All DEBUG=False in production
- [ ] All credentials in environment variables
- [ ] HTTPS/SSL enforced
- [ ] Database SSL required
- [ ] Backups configured
- [ ] Monitoring enabled
- [ ] Logging configured
- [ ] Security headers set
- [ ] CSP without unsafe directives
- [ ] Rate limiting active
- [ ] CAPTCHA enabled
- [ ] Audit logging enabled

---

## Compliance Standards

- **PCI DSS** (Payment Card Industry): Required for payment handling
- **GDPR**: Required for EU users
- **OWASP Top 10 2021**: Security framework
- **NIST Cybersecurity Framework**: Industry standard

---

## References

- [Django Security](https://docs.djangoproject.com/en/6.0/topics/security/)
- [OWASP Top 10 2021](https://owasp.org/Top10/)
- [OWASP Testing Guide](https://owasp.org/www-project-web-security-testing-guide/)
- [Django REST Framework Security](https://www.django-rest-framework.org/topics/security/)
- [CSP Guide](https://content-security-policy.com/)

---

**Report Generated**: 2024
**Status**: REQUIRES IMMEDIATE ACTION
**Next Review**: After Phase 1 remediation
