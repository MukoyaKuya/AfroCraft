# WakiliPlus Security - Quick Fix Guide

## 🚨 CRITICAL ISSUES (Fix Within 24 Hours)

### Issue #1: Remove unsafe-inline from CSP

**File**: `config/settings.py`

**Current (Lines 232-241)**:
```python
CSP_SCRIPT_SRC = (
    "'self'",
    "'unsafe-inline'",  # REMOVE THIS
    "'unsafe-eval'",    # REMOVE THIS
    ...
)
```

**Replace with**:
```python
CSP_SCRIPT_SRC = (
    "'self'",
    "https://cdn.tailwindcss.com",
    "https://meet.jit.si",
    "https://8x8.vc",
    "https://code.jquery.com",
    "https://cdn.jsdelivr.net",
)
CSP_STYLE_SRC = (
    "'self'",
    "https://fonts.googleapis.com",
    "https://cdn.jsdelivr.net",
)
```

**Time to Fix**: 15 minutes

---

### Issue #2: Remove inline event handlers

**Files affected**:
- `templates/questions/list.html` (line 109)
- `templates/questions/detail.html` (lines 70, 90, 168)
- `templates/jobs/list.html` (line 368)

**Current (Bad)**:
```html
<button onclick="toggleUpvote('{{ question.pk }}')">Vote</button>
```

**Replace with (Good)**:
```html
<button class="upvote-btn" data-id="{{ question.pk }}">Vote</button>

<script>
document.querySelectorAll('.upvote-btn').forEach(btn => {
    btn.addEventListener('click', function() {
        toggleUpvote(this.dataset.id);
    });
});
</script>
```

**Time to Fix**: 30 minutes

---

### Issue #3: Secure M-Pesa Credentials

**File**: `core/mpesa.py` (Lines 12-20)

**Current (Bad)**:
```python
def __init__(self):
    self.consumer_key = getattr(settings, 'MPESA_CONSUMER_KEY', 'key')
    self.consumer_secret = getattr(settings, 'MPESA_CONSUMER_SECRET', 'secret')
    self.passkey = getattr(settings, 'MPESA_PASSKEY', 'passkey')
```

**Replace with (Good)**:
```python
def __init__(self):
    self.consumer_key = os.getenv('MPESA_CONSUMER_KEY')
    self.consumer_secret = os.getenv('MPESA_CONSUMER_SECRET')
    self.passkey = os.getenv('MPESA_PASSKEY')

    missing = []
    if not self.consumer_key:
        missing.append('MPESA_CONSUMER_KEY')
    if not self.consumer_secret:
        missing.append('MPESA_CONSUMER_SECRET')
    if not self.passkey:
        missing.append('MPESA_PASSKEY')

    if missing:
        raise ValueError(
            f"Missing M-Pesa configuration: {', '.join(missing)}. "
            f"Set these in your .env file."
        )
```

**Add to `.env`**:
```
MPESA_CONSUMER_KEY=your_key_here
MPESA_CONSUMER_SECRET=your_secret_here
MPESA_PASSKEY=your_passkey_here
```

**Time to Fix**: 10 minutes

---

### Issue #4: Fix Mock M-Pesa Responses

**File**: `core/mpesa.py` (Lines 72-83)

**Current (Bad)**:
```python
except Exception as e:
    logger.error(f"M-Pesa Error: {e}")

    if settings.DEBUG or mpesa_env == 'sandbox':
        logger.warning(f"M-Pesa Simulation Triggered inside Exception Block: {e}")
        return {
            "ResponseCode": "0",
            "ResponseDescription": "[MOCK] Success. Request accepted for processing",
            "CheckoutRequestID": f"ws_CO_{datetime.now().strftime('%Y%m%d%H%M%S')}_MOCK"
        }
    raise e
```

**Replace with (Good)**:
```python
except Exception as e:
    logger.error(f"M-Pesa STK Push Error: {e}")

    # Only mock in development sandbox
    if settings.DEBUG and mpesa_env == 'sandbox':
        logger.warning(f"[DEV] M-Pesa Simulation: {e}")
        return {
            "ResponseCode": "0",
            "ResponseDescription": "[DEV-MOCK] Simulated successful request",
            "CheckoutRequestID": f"ws_CO_TEST_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "is_mock": True  # Flag for testing
        }

    # In production, never hide the error
    logger.critical(f"[PROD] M-Pesa API failure - payment flow broken: {e}")
    raise
```

**Time to Fix**: 10 minutes

---

### Issue #5: Add File Upload Validation

**File**: `core/views/profile.py` (Line 75)

**Current (Bad)**:
```python
if request.FILES.get('profile_image'):
    profile.profile_image = request.FILES['profile_image']
```

**Replace with (Good)**:
```python
if request.FILES.get('profile_image'):
    image_file = request.FILES['profile_image']

    # Validate size
    if image_file.size > 5 * 1024 * 1024:  # 5MB
        messages.error(request, "Image too large (max 5MB)")
        return redirect('edit_profile')

    # Validate type
    allowed_types = ['image/jpeg', 'image/png', 'image/gif']
    if image_file.content_type not in allowed_types:
        messages.error(request, "Invalid image type (use JPG, PNG, or GIF)")
        return redirect('edit_profile')

    profile.profile_image = image_file
```

**Time to Fix**: 15 minutes

---

## 🟠 HIGH PRIORITY ISSUES (Fix Within Week 1)

### Issue #6: Strengthen Password Requirements

**File**: `config/settings.py` (Lines 98-109)

**Current**:
```python
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]
```

**Replace with**:
```python
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 12}  # Increased from 8
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]
```

**Time to Fix**: 5 minutes

---

### Issue #7: Add Security Headers

**File**: `config/settings.py` (End of SECURITY section)

**Add**:
```python
# Security Headers
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_BROWSER_XSS_FILTER = True
X_FRAME_OPTIONS = 'DENY'
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'

# HSTS (HTTP Strict Transport Security)
if not DEBUG:
    SECURE_HSTS_SECONDS = 31536000  # 1 year
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
```

**Time to Fix**: 5 minutes

---

### Issue #8: Enforce HTTPS in Production

**File**: `config/settings.py`

**Add validation**:
```python
DEBUG = os.getenv('DEBUG', 'False') == 'True'

# Production Security Check
if not DEBUG:
    SECURE_SSL_REDIRECT_ENV = os.getenv('SECURE_SSL_REDIRECT', 'False')
    if SECURE_SSL_REDIRECT_ENV != 'True':
        raise ValueError(
            "ERROR: SECURE_SSL_REDIRECT must be 'True' in production.\n"
            "Set: SECURE_SSL_REDIRECT=True in your .env file"
        )
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

SECURE_SSL_REDIRECT = os.getenv('SECURE_SSL_REDIRECT', 'False') == 'True'
```

**Time to Fix**: 10 minutes

---

### Issue #9: Add Rate Limiting to Payment Endpoints

**File**: `core/views/escrow.py`

**Add to top**:
```python
from django_ratelimit.decorators import ratelimit
```

**Decorate payment functions**:
```python
@login_required
@require_POST
@ratelimit(key='user', rate='5/h', block=True)  # Max 5 payments per hour
def fund_milestone_view(request, milestone_id):
    # ... existing code ...

@login_required
@require_POST
@ratelimit(key='user', rate='10/h', block=True)  # Max 10 releases per hour
def release_milestone_view(request, milestone_id):
    # ... existing code ...
```

**Time to Fix**: 10 minutes

---

### Issue #10: Validate Numeric Inputs

**File**: `core/views/profile.py` (Lines 63-71)

**Current (Bad)**:
```python
profile.years_of_experience = int(request.POST.get('years_of_experience', 0) or 0)
profile.cases_handled = int(request.POST.get('cases_handled', 0) or 0)
profile.hourly_rate = int(request.POST.get('hourly_rate', 0) or 0)
```

**Replace with (Good)**:
```python
def validate_positive_int(value, max_val):
    try:
        num = int(value or 0)
        if num < 0 or num > max_val:
            return 0
        return num
    except (ValueError, TypeError):
        return 0

profile.years_of_experience = validate_positive_int(
    request.POST.get('years_of_experience'), max_val=70
)
profile.cases_handled = validate_positive_int(
    request.POST.get('cases_handled'), max_val=100000
)
profile.hourly_rate = validate_positive_int(
    request.POST.get('hourly_rate'), max_val=50000
)
```

**Time to Fix**: 15 minutes

---

## Configuration Checklist

### `.env` File Requirements

Create or update `.env` file with:

```bash
# Django
DEBUG=False
SECRET_KEY=your-long-random-key-here
ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com

# Database (Production)
DATABASE_URL=postgres://user:password@host:5432/dbname

# Security
SECURE_SSL_REDIRECT=True

# M-Pesa
MPESA_ENVIRONMENT=production
MPESA_CONSUMER_KEY=your-key
MPESA_CONSUMER_SECRET=your-secret
MPESA_PASSKEY=your-passkey
MPESA_SHORTCODE=254774

# Email
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password

# Caching
CACHE_BACKEND=django.core.cache.backends.redis.RedisCache
REDIS_URL=redis://localhost:6379/0

# Logging
LOG_LEVEL=INFO
```

**Time to Setup**: 20 minutes

---

## Testing the Fixes

### 1. Test CSP Headers
```bash
# Visit your site and check browser console for CSP violations
curl -I https://yoursite.com | grep Content-Security-Policy
```

### 2. Test HTTPS Enforcement
```bash
curl -I http://yoursite.com  # Should redirect to HTTPS
```

### 3. Test Password Validation
```python
# In Django shell
python manage.py shell

from django.contrib.auth.password_validation import validate_password

# Should fail (too short)
validate_password('short1')

# Should fail (no uppercase)
validate_password('password1234')

# Should pass
validate_password('MySecure123!@#')
```

### 4. Test Rate Limiting
```bash
# Send 6 rapid requests (should block on 6th)
for i in {1..6}; do curl -X POST https://yoursite.com/milestone/1/fund/; done
```

---

## Implementation Order

1. **Hour 1-2**: Fix CSP, remove unsafe directives, inline handlers
2. **Hour 3-4**: Secure M-Pesa credentials, fix mock responses
3. **Hour 5-6**: Add file validation, security headers
4. **Day 2**: Strengthen passwords, HTTPS enforcement
5. **Day 3**: Add rate limiting, input validation
6. **Week 2**: Add CAPTCHA, 2FA, audit logging

---

## Files to Review After Changes

After implementing fixes, run:

```bash
# Check for security issues
pip install safety bandit

safety check                    # Check dependencies
bandit -r core config          # Check code security

# Run tests
python manage.py test

# Collect static files
python manage.py collectstatic

# Check for hardcoded secrets
pip install detect-secrets
detect-secrets scan
```

---

## Deployment Steps

After all fixes:

```bash
# 1. Run migrations
python manage.py migrate

# 2. Collect static files
python manage.py collectstatic --noinput

# 3. Run security checks
python manage.py check --deploy

# 4. Start with HTTPS
gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 4

# 5. Set up SSL with Let's Encrypt
# (Use Certbot with Nginx/Apache)
```

---

## Monitoring After Deployment

### Enable Security Logging

```python
# In settings.py, add:
LOGGING = {
    'version': 1,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {name} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'security_log': {
            'level': 'WARNING',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': 'logs/security.log',
            'maxBytes': 10485760,  # 10MB
            'backupCount': 10,
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'django.security': {
            'handlers': ['security_log'],
            'level': 'WARNING',
            'propagate': False,
        },
    },
}
```

### Check Logs Regularly

```bash
# Monitor for security events
tail -f logs/security.log

# Look for:
# - CSRF failures
# - Authentication failures
# - Permission denied errors
# - SQL errors
```

---

## Support & Questions

- **Django Security Docs**: https://docs.djangoproject.com/en/6.0/topics/security/
- **OWASP**: https://owasp.org/
- **CSP Documentation**: https://content-security-policy.com/
- **M-Pesa Integration**: https://developer.safaricom.co.ke/

---

**Total Implementation Time**: ~4-6 hours
**Complexity**: Medium
**Risk**: Low (backward compatible)
