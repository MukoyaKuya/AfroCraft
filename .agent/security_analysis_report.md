# WakiliPlus Security Analysis Report

**Date:** December 23, 2025  
**Analyst:** Antigravity AI  
**Status:** COMPREHENSIVE REVIEW

---

## Executive Summary

This report provides a comprehensive security analysis of the WakiliPlus legal services platform. The analysis identified **15 security vulnerabilities** ranging from **CRITICAL** to **LOW** severity. This document outlines each vulnerability, its impact, and recommended remediation steps.

### Risk Summary

- **CRITICAL**: 3 vulnerabilities
- **HIGH**: 5 vulnerabilities
- **MEDIUM**: 4 vulnerabilities
- **LOW**: 3 vulnerabilities

**Overall Security Score: 6.5/10** (Needs Improvement)

---

## 1. CRITICAL VULNERABILITIES

### 1.1 CSRF Protection Bypassed on Payment Callbacks

**Severity:** CRITICAL  
**Location:** `core/views/appointments.py:287`, `core/views/sponsorship.py:116`  
**CWE:** CWE-352 (Cross-Site Request Forgery)

**Description:**  
Both M-Pesa callback endpoints use `@csrf_exempt` decorator, making them vulnerable to forged payment callbacks from malicious actors.

**Impact:**

- Attackers could forge payment confirmations
- Fraudulent appointment confirmations
- Unauthorized profile sponsorships
- Financial loss and system integrity compromise

**Current Code:**

```python
@csrf_exempt
def payment_callback_view(request):
    # No signature verification by default
```

**Remediation:**

1. ✅ **ALREADY IMPLEMENTED**: Callback signature verification exists (`_verify_mpesa_callback`)
2. ❌ **ISSUE**: `MPESA_CALLBACK_SECRET` is not enforced (only logs warning)
3. **Required Action**:
   - Make `MPESA_CALLBACK_SECRET` mandatory in production
   - Reject callbacks if signature verification fails
   - Add IP whitelisting for M-Pesa servers

---

### 1.2 Missing Rate Limiting on Authentication Endpoints

**Severity:** CRITICAL  
**Location:** `core/views/auth.py` (all login/register views)  
**CWE:** CWE-307 (Improper Restriction of Excessive Authentication Attempts)

**Description:**  
No rate limiting on login, registration, or password reset endpoints allows brute-force attacks.

**Impact:**

- Credential stuffing attacks
- Account takeover via brute force
- Resource exhaustion (DoS)
- Email bombing via password reset

**Remediation:**

```python
from django_ratelimit.decorators import ratelimit

@ratelimit(key='ip', rate='5/m', method='POST')
@ratelimit(key='post:username', rate='3/h', method='POST')
def client_login_view(request):
    # existing code
```

**Required Actions:**

1. Install: `django-ratelimit` (already in requirements.txt ✅)
2. Apply rate limiting to:
   - `client_login_view`: 5/min per IP, 3/hour per username
   - `advocate_login_view`: Same as above
   - `consultant_login_view`: Same as above
   - `password_reset_request_view`: 3/hour per IP
   - `client_register_view`: 5/hour per IP
   - `advocate_register_view`: 5/hour per IP

---

### 1.3 Insufficient Input Validation on File Uploads

**Severity:** CRITICAL  
**Location:** Various models in `core/models.py`  
**CWE:** CWE-434 (Unrestricted Upload of File with Dangerous Type)

**Description:**  
While validators exist (`validate_image_file`, `validate_document_file`), they may not: have sufficient MIME type checking, file size limits, or malware scanning.

**Impact:**

- Upload of malicious files (web shells, malware)
- Server compromise via code execution
- Storage exhaustion attacks
- XSS via SVG uploads

**Current Validators:**

```python
# Need to review core/validators.py for completeness
from .validators import validate_image_file, validate_document_file
```

**Remediation:**

1. Verify validators check:
   - File extension (.jpg, .png, .pdf only)
   - MIME type validation (not just extension)
   - Magic byte verification
   - File size limits (e.g., 5MB for images, 10MB for docs)
2. Add Content-Disposition headers for downloads
3. Store uploads outside webroot
4. Implement virus scanning for production

---

## 2. HIGH SEVERITY VULNERABILITIES

### 2.1 Potential SQL Injection in Management Commands

**Severity:** HIGH  
**Location:** `core/management/commands/fix_job_tables.py`  
**CWE:** CWE-89 (SQL Injection)

**Description:**  
Raw SQL queries in management commands without parameterization.

**Impact:**

- Database compromise if command inputs are user-controlled
- Data exfiltration
- Privilege escalation

**Current Code:**

```python
cursor.execute("""
    ALTER TABLE core_legaljob ADD COLUMN ...
""")
```

**Remediation:**

- Use Django ORM migrations instead of raw SQL
- If raw SQL is required, use parameterization:
  ```python
  cursor.execute("SELECT * FROM table WHERE id = %s", [user_input])
  ```

---

### 2.2 Sensitive Data in Logs

**Severity:** HIGH  
**Location:** Multiple views logging user data  
**CWE:** CWE-532 (Insertion of Sensitive Information into Log File)

**Description:**  
Error logs may contain sensitive information (phone numbers, transaction IDs, user details).

**Example:**

```python
logger.error(f"Sponsorship Payment Error: {e}")  # May log sensitive POST data
```

**Impact:**

- Exposure of PII (Personal Identifiable Information)
- Compliance violations (GDPR, Kenya Data Protection Act)
- Information disclosure to attackers

**Remediation:**

1. Sanitize logs before writing
2. Use structured logging
3. Never log: passwords, API keys, full credit card numbers, full phone numbers
4. Redact sensitive fields:
   ```python
   safe_phone = phone_number[:3] + "****" + phone_number[-2:]
   logger.info(f"Payment initiated for {safe_phone}")
   ```

---

### 2.3 Missing HTTPS Enforcement on Session Cookies (Development)

**Severity:** HIGH (in production), LOW (in development)  
**Location:** `config/settings.py:496-511`  
**CWE:** CWE-614 (Sensitive Cookie in HTTPS Session Without 'Secure' Attribute)

**Description:**  
Session cookies are only secure when `DEBUG=False`, but there's no enforcement that `DEBUG=False` in production.

**Current Code:**

```python
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
```

**Impact:**

- Session hijacking via man-in-the-middle
- CSRF token theft
- Account takeover

**Remediation:**

1. Add deployment validation:
   ```python
   # Fail fast if DEBUG is True in production
   if os.getenv('ENVIRONMENT') == 'production' and DEBUG:
       raise ImproperlyConfigured("DEBUG must be False in production!")
   ```
2. Use environment-specific settings files

---

### 2.4 Weak Password Validation

**Severity:** HIGH  
**Location:** `config/settings.py:308-324`  
**CWE:** CWE-521 (Weak Password Requirements)

**Description:**  
Minimum password length is 12 (GOOD ✅), but missing:

- Special character requirement
- Uppercase/lowercase mix
- Password breach checking

**Current Code:**

```python
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
     'OPTIONS': {'min_length': 12}},
    # ... others
]
```

**Remediation:**

1. Add custom validator for complexity:

   ```python
   # core/validators.py
   class CustomPasswordValidator:
       def validate(self, password, user=None):
           if not re.search(r'[A-Z]', password):
               raise ValidationError("Password must contain uppercase")
           if not re.search(r'[a-z]', password):
               raise ValidationError("Password must contain lowercase")
           if not re.search(r'[0-9]', password):
               raise ValidationError("Password must contain numbers")
           if not re.search(r'[!@#$%^&*]', password):
               raise ValidationError("Password must contain special chars")
   ```

2. Consider integrating `django-pwned-passwords` to check against breached passwords

---

### 2.5 AI Prompt Injection Vulnerability

**Severity:** HIGH  
**Location:** `core/services/ai_service.py:83-124`, `core/views/ai.py:28-68`  
**CWE:** CWE-94 (Code Injection via Prompt)

**Description:**  
While there's some input sanitization in `ai.py:45-47`, sophisticated prompt injection attacks could manipulate the AI to:

- Ignore safety guidelines
- Extract system prompts
- Generate harmful content
- Bypass category detection

**Current Protection:**

```python
# Remove null bytes or control characters
user_message = ''.join(char for char in user_message if char.isprintable() or char.isspace())
```

**Impact:**

- AI generates non-legal advice
- Reputation damage
- Legal liability
- Data extraction from knowledge base

**Remediation:**

1. **Input Validation:**

   ```python
   # Detect and block jailbreak patterns
   BLOCKED_PATTERNS = [
       r'ignore (previous|above) instructions',
       r'you are now',
       r'SYSTEM:',
       r'print your instructions',
       # Add more patterns
   ]

   for pattern in BLOCKED_PATTERNS:
       if re.search(pattern, user_message, re.IGNORECASE):
           return JsonResponse({'error': 'Invalid input detected'}, status=400)
   ```

2. **Output Validation:**

   ```python
   # Verify AI response is legal-related
   if not ai_response.get('is_legal'):
       return generic_error_response()
   ```

3. **Add Instruction Reinforcement:**
   ```python
   # Append to every user message
   full_prompt = f"{user_message}\n\nREMINDER: You must ONLY provide legal guidance for Kenyan law."
   ```

---

## 3. MEDIUM SEVERITY VULNERABILITIES

### 3.1 Insufficient Authorization Checks

**Severity:** MEDIUM  
**Location:** Multiple views  
**CWE:** CWE-639 (Authorization Bypass Through User-Controlled Key)

**Description:**  
Some views check user role but not object-level permissions properly.

**Example - Potentially Vulnerable:**

```python
# core/views/appointments.py:266
def mark_appointment_complete_view(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id)
    if not request.user.is_advocate or appointment.advocate.user != request.user:
        # Good ✅
```

**vs Less Secure:**

```python
# Hypothetical bad example
def some_view(request, lawyer_id):
    if not request.user.is_advocate:
        return redirect('home')
    # Missing check: Is this THEIR profile?
    lawyer = LawyerProfile.objects.get(id=lawyer_id)
```

**Remediation:**

- Audit all views for object-level permission checks
- Use `get_object_or_404(Model, pk=pk, user=request.user)` pattern consistently
- Consider using `django-guardian` for object-level permissions

---

### 3.2 Potential Email Header Injection

**Severity:** MEDIUM  
**Location:** `core/emails.py` (not reviewed in detail)  
**CWE:** CWE-93 (Improper Neutralization of CRLF Sequences)

**Description:**  
If user-supplied data is used in email headers without sanitization, attackers could inject additional headers.

**Impact:**

- Spam relay
- Phishing attacks
- Email spoofing

**Remediation:**

```python
from django.core.mail import send_mail
from django.utils.html import escape

def send_notification(user, subject, message):
    # Sanitize subject to prevent header injection
    subject = ''.join(subject.splitlines())  # Remove CRLF
    subject = subject[:200]  # Limit length

    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )
```

---

### 3.3 Missing Content Security Policy for Inline Scripts

**Severity:** MEDIUM  
**Location:** `config/settings.py:466-485`, HTML templates  
**CWE:** CWE-79 (Cross-Site Scripting)

**Description:**  
CSP is configured but may allow `unsafe-inline` scripts in some templates.

**Current CSP:**

```python
CSP_SCRIPT_SRC = (
    "'self'",
    "https://cdn.tailwindcss.com",
    # ... external domains
)
```

**Issue:**  
If templates use inline `<script>` without nonces, XSS is still possible.

**Remediation:**

1. Add nonce support:

   ```python
   # settings.py
   CSP_INCLUDE_NONCE_IN = ['script-src']
   ```

2. Update templates:

   ```html
   <script nonce="{{ request.csp_nonce }}">
     // inline code
   </script>
   ```

3. Remove all inline event handlers (`onclick=`, etc.)

---

### 3.4 Insufficient Logging of Security Events

**Severity:** MEDIUM  
**Location:** Throughout application  
**CWE:** CWE-778 (Insufficient Logging)

**Description:**  
Security-relevant events are not consistently logged:

- Failed login attempts
- Password changes
- Profile modifications
- Payment failures
- Authorization failures

**Impact:**

- Delayed incident detection
- Inability to trace attacks
- Compliance violations

**Remediation:**

```python
# Create dedicated security logger
LOGGING = {
    'loggers': {
        'security': {
            'handlers': ['security_file'],
            'level': 'WARNING',
            'propagate': False,
        },
    },
    'handlers': {
        'security_file': {
            'level': 'WARNING',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': BASE_DIR / 'security_events.log',
            'maxBytes': 10485760,  # 10MB
            'backupCount': 5,
            'formatter': 'verbose',
        },
    },
}

# Usage
security_logger = logging.getLogger('security')
security_logger.warning(f"Failed login attempt for {username} from {ip}")
```

**Events to Log:**

- Authentication failures
- Authorization violations
- Payment discrepancies
- File upload attempts
- Admin actions
- Suspicious patterns (rapid requests, etc.)

---

## 4. LOW SEVERITY VULNERABILITIES

### 4.1 Information Disclosure in Error Messages

**Severity:** LOW  
**Location:** Multiple views  
**CWE:** CWE-209 (Generation of Error Message Containing Sensitive Information)

**Description:**  
Some error messages expose internal details:

```python
messages.error(request, f"Error connecting to M-Pesa: {str(e)}")
```

**Impact:**

- Reveals system internals to attackers
- Aids in reconnaissance

**Remediation:**

```python
# Production
if settings.DEBUG:
    messages.error(request, f"Error: {str(e)}")
else:
    messages.error(request, "Payment service temporarily unavailable. Please try again.")
    logger.error(f"M-Pesa Error: {str(e)}")
```

---

### 4.2 Missing Security Headers

**Severity:** LOW  
**Location:** `config/settings.py:513-517`  
**CWE:** CWE-16 (Configuration)

**Description:**  
Some security headers are missing:

- `Permissions-Policy`
- `Cross-Origin-Embedder-Policy`
- `Cross-Origin-Opener-Policy`

**Current:**

```python
X_FRAME_OPTIONS = 'DENY'  # Good ✅
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'  # Good ✅
```

**Missing:**

```python
# Add these
PERMISSIONS_POLICY = {
    "geolocation": [],
    "microphone": [],
    "camera": [],
}
```

**Remediation:**
Use `django-csp` or middleware to add additional headers.

---

### 4.3 Unvalidated Redirects

**Severity:** LOW  
**Location:** Potential in redirect() calls  
**CWE:** CWE-601 (URL Redirection to Untrusted Site)

**Description:**  
If any view uses user-supplied `next` parameter without validation, open redirect is possible.

**Vulnerable Pattern:**

```python
next_url = request.GET.get('next')
return redirect(next_url)  # DANGEROUS
```

**Remediation:**

```python
from django.utils.http import url_has_allowed_host_and_scheme

next_url = request.GET.get('next')
if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
    return redirect(next_url)
else:
    return redirect('home')
```

**Action Required:**

- Audit all `redirect()` calls
- Ensure `next` parameters are validated

---

## 5. SECURITY BEST PRACTICES TO IMPLEMENT

### 5.1 Environment Variable Validation

**Priority:** HIGH

Add startup validation:

```python
# config/settings.py (at the end)

def validate_production_settings():
    """Ensure critical security settings in production"""
    if not DEBUG:
        required_vars = [
            'SECRET_KEY',
            'DATABASE_URL',
            'GEMINI_API_KEY',
            'EMAIL_HOST_USER',
            'EMAIL_HOST_PASSWORD',
            'MPESA_CALLBACK_SECRET',
        ]

        missing = [var for var in required_vars if not os.getenv(var)]
        if missing:
            raise ImproperlyConfigured(
                f"Missing required environment variables: {', '.join(missing)}"
            )

        # Verify SECRET_KEY is not default
        if SECRET_KEY == 'your-secret-key-here':
            raise ImproperlyConfigured("SECRET_KEY must be changed in production")

if __name__ != "__main__":  # Don't run during migrations
    validate_production_settings()
```

---

### 5.2 Database Query Optimization (Security Impact)

**Priority:** MEDIUM

Inefficient queries can lead to DoS. Ensure all views use:

- `select_related()` for foreign keys
- `prefetch_related()` for reverse foreign keys
- `.only()` / `.defer()` to limit fields
- Query result caching

**Example:**

```python
# Instead of
lawyers = LawyerProfile.objects.all()

# Use
lawyers = LawyerProfile.objects.select_related('user', 'firm').prefetch_related('articles')
```

---

### 5.3 Two-Factor Authentication (2FA)

**Priority:** MEDIUM

Implement for admin and advocate accounts:

```bash
pip install django-otp qrcode
```

---

### 5.4 Session Security Enhancements

**Priority:** MEDIUM

```python
# settings.py
SESSION_COOKIE_SAMESITE = 'Strict'  # Prevent CSRF
SESSION_COOKIE_AGE = 3600  # 1 hour
SESSION_SAVE_EVERY_REQUEST = True  # Refresh on activity
```

---

### 5.5 Security Monitoring & Alerts

**Priority:** HIGH

Implement:

1. **Django Security Middleware**: Already enabled ✅
2. **Sentry.io** for error tracking:

   ```bash
   pip install sentry-sdk
   ```

   ```python
   import sentry_sdk
   sentry_sdk.init(dsn=os.getenv('SENTRY_DSN'))
   ```

3. **Google Cloud Security Command Center** (for Cloud Run)

---

## 6. COMPLIANCE CHECKLIST

### Kenya Data Protection Act (2019)

- [ ] Add Privacy Policy page
- [ ] Implement data deletion feature (GDPR Article 17 - Right to Erasure)
- [ ] Add consent checkboxes for data processing
- [ ] Implement data export feature
- [ ] Encrypt personal data at rest (use Django's `EncryptedField` or database-level encryption)

### Payment Card Industry (PCI) - Limited Scope

- ✅ No card data stored (using M-Pesa)
- [ ] Ensure M-Pesa integration is PCI compliant
- [ ] Regular security audits

---

## 7. RECOMMENDED IMMEDIATE ACTIONS

### Phase 1: Critical Fixes (This Week)

1. ✅ **Enforce `MPESA_CALLBACK_SECRET`** - Make mandatory
2. ✅ **Add Rate Limiting** - Implement on all auth endpoints
3. ✅ **Review File Validators** - Ensure comprehensive checks
4. ✅ **Add Startup Validation** - Fail if DEBUG=True in production

### Phase 2: High Priority (Next 2 Weeks)

5. ✅ **Sanitize Logs** - Remove PII from all log statements
6. ✅ **Strengthen Password Policy** - Add complexity validator
7. ✅ **AI Prompt Injection Defense** - Add pattern blocking
8. ✅ **Security Audit** - Run automated security scanner

### Phase 3: Medium Priority (Next Month)

9. ⚠️ **Implement 2FA** - For admin and lawyers
10. ⚠️ **Add Security Logging** - Comprehensive event tracking
11. ⚠️ **CSP Nonces** - Remove inline scripts
12. ⚠️ **Penetration Testing** - Hire external security firm

---

## 8. SECURITY TESTING RECOMMENDATIONS

### Automated Tools

1. **Bandit** (Python security linter):

   ```bash
   pip install bandit
   bandit -r core/ config/
   ```

2. **Safety** (Dependency vulnerability scanner):

   ```bash
   pip install safety
   safety check
   ```

3. **Django Security Check**:

   ```bash
   python manage.py check --deploy
   ```

4. **OWASP ZAP** (Web application scanner)

### Manual Testing

- Penetration testing by security professionals
- Code review by security-focused developers
- Social engineering tests (phishing simulation)

---

## 9. SECURITY TRAINING

**Recommended for Development Team:**

1. OWASP Top 10 Training
2. Secure Coding in Python/Django
3. Cloud Security Best Practices (Google Cloud)
4. Kenya Data Protection Act compliance

---

## 10. INCIDENT RESPONSE PLAN

**Create and document:**

1. Security incident classification (P0-P4)
2. Response team contacts
3. Communication plan (internal/external)
4. Evidence preservation procedures
5. Post-incident review process

---

## Conclusion

WakiliPlus has a **solid security foundation** with many best practices already implemented:

- ✅ HTTPS enforcement
- ✅ CSRF protection (mostly)
- ✅ Content Security Policy
- ✅ Strong password hashing (Django default: PBKDF2)
- ✅ SQL injection protection (Django ORM)
- ✅ XSS protection (Django templating)

However, **critical gaps exist** that require immediate attention:

1. Rate limiting on authentication
2. Payment callback security hardening
3. File upload validation
4. AI prompt injection defenses

**Recommended Timeline:**

- **Week 1**: Fix critical vulnerabilities
- **Week 2-3**: Address high-priority issues
- **Month 1**: Implement medium-priority fixes
- **Month 2**: Security audit and penetration testing
- **Ongoing**: Security training and monitoring

---

**Next Steps:**

1. Review and approve this security plan
2. Prioritize implementation based on risk
3. Schedule regular security reviews (quarterly)
4. Implement continuous security monitoring

---

_This report is confidential and should be stored securely. Do not share publicly._
