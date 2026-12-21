# WakiliPlus Security - Verification Checklist

Use this checklist to verify that all security patches have been properly implemented.

---

## Current Enterprise Release Gate (June 2026)

Run this before declaring production readiness:

```bash
DEBUG=False RUN_PRODUCTION_CHECKS=True python manage.py check
```

The command must pass with:

- [ ] `SECRET_KEY` set to a strong non-default value
- [ ] `ALLOWED_HOSTS` set to explicit production domains
- [ ] `CSRF_TRUSTED_ORIGINS` set to explicit HTTPS origins with no wildcards
- [ ] `ENABLE_PROFILING=False`; Silk absent from production apps, middleware, and URLs
- [ ] `REDIS_URL` or an equivalent shared cache backend configured
- [ ] `MPESA_ENVIRONMENT=production`
- [ ] `MPESA_CONSUMER_KEY`, `MPESA_CONSUMER_SECRET`, `MPESA_PASSKEY`, `MPESA_SHORTCODE`, `MPESA_CALLBACK_URL`, and `MPESA_CALLBACK_SECRET` set
- [ ] `MPESA_SHORTCODE` is not the sandbox shortcode `174379`
- [ ] `MPESA_CALLBACK_URL` uses HTTPS
- [ ] `EMAIL_HOST_USER` and `EMAIL_HOST_PASSWORD` set
- [ ] `SENTRY_DSN` set
- [ ] `GS_BUCKET_NAME` set for production media storage
- [ ] `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, and `CSRF_COOKIE_SECURE` enabled
- [ ] `ACCOUNT_EMAIL_VERIFICATION=mandatory`
- [ ] Production `CSP_SCRIPT_SRC` excludes development CDN sources such as Tailwind CDN, jsDelivr, unpkg, and jQuery CDN

CI also runs this gate in `.github/workflows/ci.yml`.

---

## Phase 1: Critical Fixes (Week 1)

### 1. Content Security Policy (CSP) - CRITICAL

**Verification Steps:**

```bash
# Check if unsafe directives are removed
grep -n "unsafe-inline\|unsafe-eval" config/settings.py
```

**Expected Output**: No matches (if matches found, fix still needed)

**Manual Check**:
- [ ] Open `config/settings.py`
- [ ] Find `CSP_SCRIPT_SRC` section
- [ ] Verify NO `'unsafe-inline'` in CSP_SCRIPT_SRC
- [ ] Verify NO `'unsafe-eval'` in CSP_SCRIPT_SRC
- [ ] Verify NO `'unsafe-inline'` in CSP_STYLE_SRC

**Browser Test**:
1. Open application in Chrome
2. Open DevTools (F12)
3. Go to Console tab
4. Trigger inline script (if any)
5. Check for CSP violation errors
6. Should see: "Refused to execute inline script due to CSP"

**Status**:
- [ ] Verified & Working
- [ ] Issues Found (fix needed)

---

### 2. M-Pesa Credentials Validation - CRITICAL

**Verification Steps:**

```bash
# Check that getattr with defaults is removed
grep -n "getattr.*MPESA.*'key'\|'secret'\|'passkey'" core/mpesa.py
```

**Expected Output**: No matches

**Code Review**:
- [ ] Open `core/mpesa.py`
- [ ] Find `__init__` method
- [ ] Verify uses `os.getenv()` NOT `getattr()`
- [ ] Verify raises `ValueError` if credentials missing
- [ ] Verify all three credentials (key, secret, passkey) are validated

**Runtime Test**:
```python
# In Django shell: python manage.py shell
from core.mpesa import MpesaService

# Test 1: Should work (if .env configured)
try:
    service = MpesaService()
    print("✓ M-Pesa initialized successfully")
except ValueError as e:
    print(f"❌ Error: {e}")

# Test 2: Test with missing env var
import os
os.environ.pop('MPESA_CONSUMER_KEY', None)
try:
    from importlib import reload
    import core.mpesa
    reload(core.mpesa)
    service = core.mpesa.MpesaService()
    print("❌ FAILED: Should have raised error")
except ValueError:
    print("✓ Correctly raises error on missing credentials")
```

**Status**:
- [ ] Verified & Working
- [ ] Issues Found (fix needed)

---

### 3. Mock M-Pesa Responses - CRITICAL

**Verification Steps:**

```bash
# Check for mock success responses
grep -n "\[MOCK\].*Success\|ResponseCode.*0.*Mock" core/mpesa.py
```

**Expected Output**: Only in sandbox/dev context

**Code Review**:
- [ ] Open `core/mpesa.py`
- [ ] Find exception handler (except block)
- [ ] Verify mock response only if: `settings.DEBUG and mpesa_env == 'sandbox'`
- [ ] Verify production raises actual error
- [ ] Verify mock response marked with `"is_mock": True` flag

**Testing**:
```python
# In Django shell
from unittest.mock import patch
from core.mpesa import MpesaService

service = MpesaService()

# Simulate API failure
with patch('core.mpesa.requests.get', side_effect=Exception("API Error")):
    try:
        result = service.get_access_token()
        if 'is_mock' in result:
            print("✓ Returns mock response in sandbox")
        else:
            print("✓ Returns real error")
    except Exception as e:
        print("✓ Raises error in production-like environment")
```

**Status**:
- [ ] Verified & Working
- [ ] Issues Found (fix needed)

---

### 4. File Upload Validation - CRITICAL

**Verification Steps:**

```bash
# Check for file validation
grep -n "image_file.size\|content_type\|allowed_types" core/views/profile.py
```

**Expected Output**: Multiple matches for validation code

**Code Review**:
- [ ] Open `core/views/profile.py`
- [ ] Find `edit_profile_view` function
- [ ] Verify file size check (should reject > 5MB)
- [ ] Verify content_type validation
- [ ] Verify allowed types: ['image/jpeg', 'image/png', 'image/gif']
- [ ] Verify error messages returned to user

**Manual Testing**:
1. Login to application
2. Go to profile edit page
3. Try uploading:
   - [ ] Valid JPG file → Should accept
   - [ ] Valid PNG file → Should accept
   - [ ] Large file (>5MB) → Should reject
   - [ ] PDF file → Should reject
   - [ ] EXE file → Should reject
4. Check error messages are shown

**Status**:
- [ ] Verified & Working
- [ ] Issues Found (fix needed)

---

### 5. HTTPS Enforcement - CRITICAL

**Verification Steps:**

```bash
# Check HTTPS configuration
grep -n "SECURE_SSL_REDIRECT\|SESSION_COOKIE_SECURE\|CSRF_COOKIE_SECURE" config/settings.py | head -10
```

**Expected Output**: Should see SECURE_SSL_REDIRECT check

**Code Review**:
- [ ] Open `config/settings.py`
- [ ] Verify production check for SECURE_SSL_REDIRECT
- [ ] Verify raises error if not set in production
- [ ] Verify SESSION_COOKIE_SECURE = True when SSL enabled
- [ ] Verify CSRF_COOKIE_SECURE = True when SSL enabled

**Environment Setup**:
- [ ] Verify `.env` has `SECURE_SSL_REDIRECT=True` (production)
- [ ] Verify `.env` has `DEBUG=False` (production)

**Browser Test**:
```bash
# Try accessing with HTTP (should redirect to HTTPS)
curl -I http://your-domain.com
# Should see: HTTP/1.1 301 Moved Permanently
# Location: https://your-domain.com/
```

**Status**:
- [ ] Verified & Working
- [ ] Issues Found (fix needed)

---

### 6. Inline Event Handlers Removal - CRITICAL

**Verification Steps:**

```bash
# Check for remaining inline handlers
grep -rn "onclick=\|onload=\|onerror=\|onchange=" templates/
```

**Expected Output**: Minimal matches (only in dynamic script blocks, not HTML)

**Code Review**:
- [ ] Open `templates/questions/list.html`
- [ ] Verify NO `onclick="toggleUpvote"` in button HTML
- [ ] Verify uses `class="upvote-btn"` and `data-question-id` instead
- [ ] Repeat for `templates/questions/detail.html`
- [ ] Repeat for `templates/jobs/list.html`
- [ ] Verify JavaScript event listeners added at end of templates

**Browser Test**:
1. Open question page
2. Open DevTools (F12)
3. Go to Console tab
4. Click "Vote" button
5. Should work without errors
6. Should NOT see inline script in HTML: `onclick="..."`

**Status**:
- [ ] Verified & Working
- [ ] Issues Found (fix needed)

---

### 7. Rate Limiting on Payments - CRITICAL

**Verification Steps:**

```bash
# Check for rate limiting decorators
grep -n "@ratelimit.*rate=" core/views/escrow.py
```

**Expected Output**: Multiple @ratelimit decorators

**Code Review**:
- [ ] Open `core/views/escrow.py`
- [ ] Find `fund_milestone_view` - should have `@ratelimit(key='user', rate='5/h')`
- [ ] Find `release_milestone_view` - should have `@ratelimit(key='user', rate='10/h')`
- [ ] Find other payment endpoints - all should have rate limiting

**Testing**:
```python
# In Django test
from django.test import Client
from django.contrib.auth.models import User

client = Client()
user = User.objects.create_user('test', 'test@test.com', 'pass')
client.force_login(user)

# Make 6 rapid payment requests (should block on 6th)
for i in range(6):
    response = client.post(f'/milestone/{milestone_id}/fund/')
    print(f"Request {i}: {response.status_code}")
    # Requests 1-5: 302 (redirect)
    # Request 6: 403 (Forbidden - rate limited)
```

**Manual Test**:
1. Login as user
2. Try funding same milestone 6 times rapidly
3. 6th attempt should get 429 Too Many Requests or similar

**Status**:
- [ ] Verified & Working
- [ ] Issues Found (fix needed)

---

### 8. Security Headers - HIGH

**Verification Steps:**

```bash
# Check headers are set
grep -n "SECURE_CONTENT_TYPE_NOSNIFF\|SECURE_BROWSER_XSS_FILTER\|X_FRAME_OPTIONS" config/settings.py
```

**Expected Output**: All headers should be present

**Code Review**:
- [ ] Open `config/settings.py`
- [ ] Verify: `SECURE_CONTENT_TYPE_NOSNIFF = True`
- [ ] Verify: `SECURE_BROWSER_XSS_FILTER = True`
- [ ] Verify: `X_FRAME_OPTIONS = 'DENY'`
- [ ] Verify: `SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'`

**Browser Test**:
```bash
# Check HTTP headers
curl -I https://your-domain.com
```

**Expected Headers**:
```
X-Content-Type-Options: nosniff
X-XSS-Protection: 1; mode=block
X-Frame-Options: DENY
Referrer-Policy: strict-origin-when-cross-origin
Strict-Transport-Security: max-age=31536000
```

**Status**:
- [ ] Verified & Working
- [ ] Issues Found (fix needed)

---

## Phase 2: High Priority Fixes (Week 2)

### 9. Password Strength - HIGH

**Verification Steps**:

```bash
grep -n "min_length.*12" config/settings.py
```

**Code Review**:
- [ ] PASSWORD_VALIDATORS includes MinimumLengthValidator
- [ ] Min length is 12 (not 8)

**Testing**:
```python
# In Django shell
from django.contrib.auth.password_validation import validate_password

# Should fail (too short)
try:
    validate_password('Short1!')
    print("❌ FAILED - accepted short password")
except:
    print("✓ PASSED - rejected short password")

# Should fail (no uppercase)
try:
    validate_password('password12345')
    print("❌ FAILED - accepted no uppercase")
except:
    print("✓ PASSED - rejected no uppercase")

# Should pass
try:
    validate_password('MySecurePass123!')
    print("✓ PASSED - accepted strong password")
except:
    print("❌ FAILED - rejected strong password")
```

**Status**:
- [ ] Verified & Working
- [ ] Issues Found (fix needed)

---

### 10. Input Validation - HIGH

**Verification Steps**:

```bash
grep -n "validate_positive_int" core/views/profile.py
```

**Code Review**:
- [ ] Function `validate_positive_int` exists
- [ ] Used for: years_of_experience, cases_handled, cases_won, hourly_rate
- [ ] Validates min and max values

**Testing**:
```python
# In Django shell
from core.views.profile import validate_positive_int

# Test negative
assert validate_positive_int('-5', 0, 100) == 0, "Should reject negative"

# Test out of range
assert validate_positive_int('150', 0, 100) == 0, "Should reject out of range"

# Test valid
assert validate_positive_int('50', 0, 100) == 50, "Should accept valid"

print("✓ All input validation tests passed")
```

**Status**:
- [ ] Verified & Working
- [ ] Issues Found (fix needed)

---

### 11. Audit Logging - HIGH

**Verification Steps**:

```bash
grep -n "class AuditLog" core/models.py
```

**Code Review**:
- [ ] AuditLog model exists
- [ ] Tracks: user, action, description, ip_address, timestamp
- [ ] Used in auth views for login attempts
- [ ] Used in payment views for transactions

**Testing**:
```python
# In Django shell
from core.models import AuditLog

# Check logs were created
logs = AuditLog.objects.all()[:5]
for log in logs:
    print(f"✓ {log.action}: {log.description} by {log.user}")

# Should see LOGIN, LOGIN_FAILED, PAYMENT_SUCCESS, etc.
```

**Status**:
- [ ] Verified & Working
- [ ] Issues Found (fix needed)

---

## Phase 3: Testing & Deployment

### Security Vulnerability Scanning

**Run Django Security Check**:
```bash
python manage.py check --deploy
```

**Expected Output**: No errors or warnings

**Run Bandit (Code Security)**:
```bash
pip install bandit
bandit -r core config
```

**Expected Output**: No HIGH or CRITICAL issues

**Check Dependencies**:
```bash
pip install safety
safety check
```

**Expected Output**: No known vulnerabilities

---

### Manual Security Testing

**XSS Testing**:
- [ ] Try entering `<script>alert('XSS')</script>` in forms
- [ ] Should be escaped or rejected
- [ ] No alert should show

**CSRF Testing**:
- [ ] Any POST request should require CSRF token
- [ ] Requests without token should fail
- [ ] Check HTTP headers for CSRF cookie

**SQL Injection Testing**:
- [ ] Try entering `' OR '1'='1` in search
- [ ] Should return no results or error
- [ ] No SQL error should be shown to user

**Authentication Testing**:
- [ ] Invalid login should fail and log attempt
- [ ] Password reset tokens should expire
- [ ] Sessions should timeout

---

### Performance Testing

```bash
# Simulate load test (100 requests)
ab -n 100 -c 10 https://your-domain.com/

# Check response times are acceptable
# p50: < 200ms
# p95: < 500ms
# p99: < 1000ms
```

---

## Final Checklist

### Before Deployment to Production

- [ ] All 7 critical issues fixed
- [ ] All tests passing: `python manage.py test`
- [ ] Django security check passing: `python manage.py check --deploy`
- [ ] Bandit scan clean (no HIGH/CRITICAL)
- [ ] Safety check clean (no known vulnerabilities)
- [ ] Database backed up
- [ ] SSL certificate installed and valid
- [ ] .env file configured with all secrets
- [ ] Monitoring/alerting set up
- [ ] Logging configured and working
- [ ] Team trained on security changes
- [ ] Incident response plan documented
- [ ] Security team sign-off obtained

### Week 1 Completion Criteria

**Must Have**:
- [ ] CSP properly configured
- [ ] M-Pesa credentials secured
- [ ] Mock responses only in sandbox
- [ ] File uploads validated
- [ ] HTTPS enforced
- [ ] Rate limiting working
- [ ] Inline handlers removed
- [ ] Security headers present

**Should Have**:
- [ ] Passwords 12+ characters
- [ ] Input validation working
- [ ] Error messages sanitized
- [ ] No sensitive data in logs

---

## Sign-Off

**Security Team**: ___________________  Date: _______

**Development Lead**: ___________________  Date: _______

**DevOps Lead**: ___________________  Date: _______

**Product Manager**: ___________________  Date: _______

---

## Post-Deployment Monitoring

**Daily**:
- [ ] Check security logs for suspicious activity
- [ ] Monitor failed login attempts
- [ ] Check for unusual payment activity

**Weekly**:
- [ ] Review audit logs
- [ ] Check application error logs
- [ ] Verify backups completed
- [ ] Check SSL certificate validity

**Monthly**:
- [ ] Security team review
- [ ] Dependency vulnerability scan
- [ ] Access logs analysis
- [ ] Update security documentation

---

**Verification Status**: _________________

**Date Completed**: _________________

**Issues Found**: _________________

**Issues Resolved**: _________________

**Next Review Date**: _________________
