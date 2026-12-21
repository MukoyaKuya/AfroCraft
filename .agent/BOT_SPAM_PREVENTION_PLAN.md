---
title: Bot & Spam Prevention Implementation Plan
created: 2025-12-24
status: In Progress
priority: Critical
---

# 🛡️ WakiliPlus Bot & Spam Prevention Strategy

## Executive Summary

This document outlines a comprehensive, multi-layered approach to prevent bot invasions and spam attacks on the WakiliPlus legal tech platform. The implementation follows security best practices and includes immediate, short-term, and long-term measures.

---

## 🎯 Objectives

1. **Prevent automated bot registration and activity**
2. **Block spam content** (posts, comments, messages)
3. **Protect against brute-force attacks**
4. **Maintain legitimate user experience**
5. **Enable monitoring and rapid response**

---

## 📊 Current Security Audit Results

### ✅ Existing Security Measures

- ✓ CSRF Protection (Django middleware enabled)
- ✓ Content Security Policy (CSP)
- ✓ Password validation (12+ chars, complexity requirements)
- ✓ Session security (HTTP-only cookies, 4-hour timeout)
- ✓ Security event logging middleware
- ✓ Email verification system exists
- ✓ Rate limiting library installed (`django-ratelimit`)

### ⚠️ Identified Vulnerabilities

#### Critical (Fix Immediately)

1. **No rate limiting implemented** on forms and endpoints
2. **No CAPTCHA protection** on registration/login
3. **No honeypot fields** in forms
4. **No spam content filtering**
5. **No IP-based blocking system**
6. **Email verification not enforced** for all actions

#### High Priority

7. **No user behavior monitoring** for spam detection
8. **No progressive trust system** (new accounts have full access)
9. **No duplicate content detection**
10. **No disposable email blocking**

#### Medium Priority

11. **Limited admin moderation tools**
12. **No automated spam pattern detection**
13. **No community reporting system** for spam
14. **No ML-based spam detection**

### 🎯 Vulnerable Endpoints (Require Protection)

#### Authentication Endpoints

- `/client/register/` - No CAPTCHA, no rate limit
- `/advocate/register/` - No CAPTCHA, no rate limit
- `/consultant/register/` - No CAPTCHA, no rate limit
- `/client/login/` - No rate limit (brute-force vulnerable)
- `/advocate/login/` - No rate limit
- `/consultant/login/` - No rate limit
- `/password-reset/` - No rate limit

#### Content Creation Endpoints

- `/questions/ask/` - No spam filter, no rate limit
- `/questions/<id>/` (POST answer) - No spam filter
- `/jobs/post/` - No spam filter
- `/jobs/<id>/propose/` - No spam filter
- `/messages/<user_id>/send/` - No spam protection
- `/appointments/<id>/review/` - No spam filter

#### Public API Endpoints

- `/api/payment/callback/` - Needs verification
- `/api/sponsorship/callback/` - Needs verification
- `/api/notifications/` - Needs authentication check

---

## 🏗️ Implementation Phases

### **Phase 1: Immediate Protection** (Critical - Day 1)

Priority: 🔴 Critical | Timeline: 24 hours

#### 1.1 Rate Limiting (All Forms & Endpoints)

**Implementation:**

```python
# core/decorators.py - Rate limiting decorators
from django_ratelimit.decorators import ratelimit

# Aggressive limits for anonymous users
@ratelimit(key='ip', rate='5/m', method='POST')  # 5 per minute
@ratelimit(key='ip', rate='20/h', method='POST') # 20 per hour

# Moderate limits for authenticated users
@ratelimit(key='user', rate='30/m', method='POST')
```

**Target Views:**

- ✓ Registration views (3/hour per IP)
- ✓ Login views (5/15m per IP, progressive backoff)
- ✓ Password reset (3/hour per IP)
- ✓ Content posting (10/hour per user)
- ✓ Message sending (30/hour per user)
- ✓ API endpoints (100/hour per user)

#### 1.2 Honeypot Fields (All Forms)

**Implementation:**

- Add invisible `website` field to all public forms
- Auto-reject if filled
- Silent rejection (no error message to avoid bot adaptation)

**Target Forms:**

- ClientRegistrationForm
- AdvocateRegistrationForm
- AppointmentForm
- JobApplicationForm
- UserReportForm

#### 1.3 Basic Spam Keyword Filtering

**Implementation:**

```python
# core/utils/spam_detector.py
SPAM_KEYWORDS = [
    'buy now', 'click here', 'limited time', 'act now',
    'make money fast', 'work from home', 'free money',
    'viagra', 'casino', 'lottery', 'bitcoin investment'
]

SPAM_URL_PATTERNS = [
    r'bit\.ly', r'tinyurl', r'goo\.gl',
    r'(https?://[^\s]+){3,}'  # 3+ links in content
]

def contains_spam(text):
    # Check keywords and URL patterns
    # Return spam score 0-100
```

#### 1.4 Email Verification Enforcement

**Implementation:**

- Require verified email before:
  - Posting questions/answers
  - Creating jobs
  - Booking appointments
  - Sending messages

### **Phase 2: Enhanced Protection** (High Priority - Week 1)

#### 2.1 Google reCAPTCHA v3 Integration

**Library:** `django-recaptcha`
**Implementation:**

- Invisible CAPTCHA on all forms
- Score-based verification (0.5+ threshold)
- Fallback to v2 checkbox for low scores

**Target Forms:**

- Registration (all types)
- Login (after 2 failed attempts)
- Password reset
- Contact forms
- Job posting
- Question/answer submission

#### 2.2 IP-Based Blocking System

**Model:**

```python
class BlockedIP(models.Model):
    ip_address = models.GenericIPAddressField()
    reason = models.CharField(max_length=255)
    blocked_at = models.DateTimeField(auto_now_add=True)
    blocked_until = models.DateTimeField(null=True)  # Null = permanent
    is_active = models.BooleanField(default=True)
```

**Middleware:**

- Check incoming requests against blocklist
- Support CIDR ranges
- Integration with StopForumSpam API

#### 2.3 User Behavior Monitoring

**Suspicious Activity Indicators:**

- Account age < 1 hour + posting
- 5+ posts in 10 minutes
- High link-to-text ratio (>30%)
- Duplicate/near-duplicate content
- Random username patterns (e.g., `user12345678`)

**Action:** Auto-flag for review, soft-ban if score > 80

#### 2.4 Disposable Email Blocking

**Implementation:**

- Maintain blocklist of disposable domains
- Use `disposable-email-domains` package
- Block at registration

**Common Domains:**

- tempmail.com, guerrillamail.com, 10minutemail.com, etc.

### **Phase 3: Advanced Features** (Week 2-3)

#### 3.1 Progressive Trust System

**Trust Levels:**

- **Level 0 (New)**: Email not verified
  - Cannot post, comment, or message
- **Level 1 (Verified)**: Email verified, <24h old
  - Can view content, limited posting (3/day)
- **Level 2 (Active)**: 24h+, 1+ helpful action
  - Normal posting limits
- **Level 3 (Trusted)**: 7d+, positive reputation
  - Higher limits, moderator privileges

#### 3.2 Content Duplication Detection

**Implementation:**

- Hash content on submission
- Check against recent submissions (24h window)
- Block exact duplicates
- Warn on near-duplicates (80%+ similarity)

**Library:** Use `difflib` or `Levenshtein`

#### 3.3 Admin Moderation Dashboard

**Features:**

- View flagged content
- User activity patterns
- Spam statistics
- Quick-ban controls
- Bulk content removal
- IP/email blocking interface

#### 3.4 Community Reporting System

**Implementation:**

- "Report Spam" button on all content
- 3+ reports = auto-hide pending review
- Track reporter accuracy (prevent abuse)

### **Phase 4: Long-Term Enhancements** (Month 2+)

#### 4.1 Machine Learning Spam Detection

**Approach:**

- Train on historical spam/ham data
- Features: word patterns, posting frequency, user behavior
- Library: `scikit-learn` or external API (Akismet)

#### 4.2 Advanced Reputation System

**Karma Points:**

- +10: Accepted answer
- +5: Upvoted content
- +2: Profile completion
- -20: Spam report confirmed
- -50: Banned

**Benefits:** Unlock features, badges, visibility

#### 4.3 Two-Factor Authentication (2FA)

**For high-risk actions:**

- Large payments
- Admin access
- Account deletion
- Settings changes

---

## 🛠️ Technical Implementation Details

### Database Schema Changes

```sql
-- Spam detection tracking
CREATE TABLE core_blockedip (
    id BIGINT PRIMARY KEY,
    ip_address INET NOT NULL,
    reason VARCHAR(255),
    blocked_at TIMESTAMP DEFAULT NOW(),
    blocked_until TIMESTAMP NULL,
    is_active BOOLEAN DEFAULT TRUE
);

CREATE TABLE core_spamreport (
    id BIGINT PRIMARY KEY,
    content_type_id INT NOT NULL,
    object_id INT NOT NULL,
    reporter_id BIGINT REFERENCES core_user(id),
    reason VARCHAR(255),
    created_at TIMESTAMP DEFAULT NOW(),
    status VARCHAR(20) DEFAULT 'pending'
);

CREATE TABLE core_usertrustlevel (
    user_id BIGINT PRIMARY KEY REFERENCES core_user(id),
    level INT DEFAULT 0,
    karma_points INT DEFAULT 0,
    last_updated TIMESTAMP DEFAULT NOW()
);

CREATE TABLE core_contenthash (
    id BIGINT PRIMARY KEY,
    content_hash VARCHAR(64) NOT NULL,
    user_id BIGINT REFERENCES core_user(id),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_contenthash_hash ON core_contenthash(content_hash);
CREATE INDEX idx_contenthash_created ON core_contenthash(created_at);
```

### Settings Configuration

```python
# config/settings.py

# Rate Limiting
RATELIMIT_ENABLE = True
RATELIMIT_USE_CACHE = 'default'

# reCAPTCHA
RECAPTCHA_PUBLIC_KEY = os.getenv('RECAPTCHA_PUBLIC_KEY')
RECAPTCHA_PRIVATE_KEY = os.getenv('RECAPTCHA_PRIVATE_KEY')
RECAPTCHA_REQUIRED_SCORE = 0.5

# Spam Protection
SPAM_DETECTION_ENABLED = True
SPAM_KEYWORDS_FILE = BASE_DIR / 'core/data/spam_keywords.txt'
DISPOSABLE_EMAIL_DOMAINS_FILE = BASE_DIR / 'core/data/disposable_domains.txt'

# Trust System
TRUST_LEVEL_THRESHOLDS = {
    0: 0,      # New user
    1: 1,      # Verified email
    2: 100,    # Active user (karma)
    3: 500,    # Trusted user
}

# Content Limits (per trust level)
DAILY_POST_LIMITS = {
    0: 0,   # Cannot post
    1: 3,   # Limited
    2: 20,  # Normal
    3: 100, # Trusted
}
```

### Middleware Stack Update

```python
MIDDLEWARE = [
    'django.middleware.gzip.GZipMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'csp.middleware.CSPMiddleware',
    'core.middleware.IPBlockMiddleware',  # NEW: IP blocking
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'core.middleware.EmailVerificationMiddleware',  # NEW: Enforce verification
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'core.middleware.LastActivityMiddleware',
    'core.middleware.SecurityEventMiddleware',
    'core.middleware.SpamDetectionMiddleware',  # NEW: Spam detection
]
```

---

## 📦 New Dependencies

```txt
# Add to requirements.txt

# CAPTCHA
django-recaptcha>=4.0

# Spam Detection
python-Levenshtein>=0.25  # Fast string similarity
disposable-email-domains>=0.0.95  # Disposable email list

# IP Geolocation (optional)
geoip2>=4.7  # IP-based country detection

# ML Spam Detection (future)
# scikit-learn>=1.3  # Uncomment when implementing ML
```

---

## 🧪 Testing Strategy

### Test Cases

#### Rate Limiting Tests

```python
def test_registration_rate_limit(self):
    # Attempt 10 registrations from same IP
    # Assert: First 3 succeed, rest blocked

def test_login_brute_force_protection(self):
    # Attempt 20 failed logins
    # Assert: Blocked after 5 attempts
```

#### Spam Detection Tests

```python
def test_spam_keyword_detection(self):
    # Post content with "BUY NOW CLICK HERE"
    # Assert: Flagged as spam

def test_honeypot_rejection(self):
    # Submit form with honeypot filled
    # Assert: Silent rejection (200 OK, no account created)
```

#### Email Verification Tests

```python
def test_unverified_cannot_post(self):
    # Login with unverified account
    # Attempt to post question
    # Assert: Redirect to verify email page
```

---

## 📊 Monitoring & Metrics

### Key Metrics to Track

1. **Registration Metrics**

   - Daily registrations
   - Registration success rate
   - Email verification rate
   - Registrations blocked by CAPTCHA/rate limit

2. **Spam Metrics**

   - Content flagged as spam
   - False positive rate
   - User reports processed
   - IPs blocked

3. **Security Events**
   - Failed login attempts
   - Rate limit violations
   - Honeypot triggers
   - Suspicious activity alerts

### Dashboard Alerts

**Critical Alerts (Immediate Response):**

- 10+ registrations from same IP in 1 hour
- 100+ failed login attempts in 15 minutes
- Sudden spike in spam reports

**Warning Alerts:**

- Email verification rate < 50%
- CAPTCHA fail rate > 20%
- 5+ IPs blocked in 1 day

---

## 🚀 Deployment Plan

### Pre-Deployment Checklist

- [ ] All tests passing
- [ ] reCAPTCHA keys configured
- [ ] Rate limit Redis/cache configured
- [ ] Spam keyword lists loaded
- [ ] Admin dashboard accessible
- [ ] Monitoring alerts configured
- [ ] Rollback plan ready

### Deployment Steps

1. **Database migrations** (new tables)
2. **Static files collection** (CAPTCHA assets)
3. **Environment variables** (reCAPTCHA keys)
4. **Cache warmup** (rate limit counters)
5. **Gradual rollout** (enable for 10% → 50% → 100%)
6. **Monitor metrics** (first 24 hours)

### Rollback Triggers

- Email verification rate drops > 30%
- User complaints about false spam blocks
- CAPTCHA causing > 20% registration drop
- Performance degradation (response time > 2x)

---

## 📝 Success Criteria

### Phase 1 (24 hours)

- ✅ Zero successful bot registrations
- ✅ All forms have honeypot fields
- ✅ Rate limiting active on all endpoints
- ✅ Email verification enforced

### Phase 2 (Week 1)

- ✅ CAPTCHA blocking 90%+ bot attempts
- ✅ IP blocking system operational
- ✅ Spam content blocked < 1% false positives
- ✅ Admin can review/block users

### Phase 3 (Week 2-3)

- ✅ Trust system implemented
- ✅ Duplicate content detection working
- ✅ Community reporting functional
- ✅ < 5 spam posts per day reach users

### Long-Term (Month 2+)

- ✅ ML model deployed (80%+ accuracy)
- ✅ Advanced reputation system
- ✅ Bot registration attempts < 1/day
- ✅ User-reported spam resolved < 1 hour

---

## 🔗 Resources

### Libraries & Tools

- Django Ratelimit: https://django-ratelimit.readthedocs.io/
- Django reCAPTCHA: https://github.com/praekelt/django-recaptcha
- StopForumSpam API: https://www.stopforumspam.com/
- Akismet (Spam Detection): https://akismet.com/

### References

- OWASP Automated Threats: https://owasp.org/www-project-automated-threats-to-web-applications/
- Django Security Best Practices: https://docs.djangoproject.com/en/stable/topics/security/

---

## 👥 Team & Responsibilities

| Role          | Responsibility                 | Owner         |
| ------------- | ------------------------------ | ------------- |
| Backend Lead  | Rate limiting, middleware      | Dev Team      |
| Frontend Lead | CAPTCHA integration, honeypots | Dev Team      |
| Security Lead | IP blocking, monitoring        | Security Team |
| QA Lead       | Testing, validation            | QA Team       |
| DevOps Lead   | Deployment, monitoring         | DevOps Team   |

---

## 📅 Timeline

| Phase              | Start   | End     | Status         |
| ------------------ | ------- | ------- | -------------- |
| Phase 1: Immediate | Day 1   | Day 1   | 🟡 In Progress |
| Phase 2: Enhanced  | Day 2   | Week 1  | ⚪ Pending     |
| Phase 3: Advanced  | Week 2  | Week 3  | ⚪ Pending     |
| Phase 4: Long-Term | Month 2 | Month 3 | ⚪ Pending     |

---

**Document Version:** 1.0  
**Last Updated:** 2025-12-24  
**Next Review:** 2025-12-31
