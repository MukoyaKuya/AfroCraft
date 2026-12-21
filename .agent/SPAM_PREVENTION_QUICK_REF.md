# 🛡️ Bot & Spam Prevention - Quick Reference Card

## 🚀 Quick Start (3 Steps)

### 1. Run Migrations

```powershell
mkdir logs
.\.venv\Scripts\Activate.ps1
python manage.py makemigrations core
python manage.py migrate
deactivate
```

### 2. Add Honeypot to Forms

```html
<input
  type="text"
  name="website"
  style="display:none !important;"
  tabindex="-1"
  autocomplete="off"
/>
```

### 3. Protect Views

```python
from core.decorators import safe_ratelimit, check_honeypot, require_email_verified, check_spam_content

@safe_ratelimit(key='user', rate='10/h')
@require_email_verified
@check_honeypot()
@check_spam_content(content_field='content')
def my_view(request):
    ...
```

---

## 📚 Available Decorators

```python
# Rate Limiting
@safe_ratelimit(key='ip', rate='5/m')      # IP-based, 5 per minute
@safe_ratelimit(key='user', rate='10/h')   # User-based, 10 per hour

# Bot Detection
@check_honeypot(field_name='website')      # Detect bots filling hidden fields

# Email Verification
@require_email_verified                     # Redirect if email not verified

# Spam Detection
@check_spam_content(content_field='content')         # Block spam content
@check_duplicate_content(content_field='description') # Prevent duplicates

# Trust System
@check_trust_level(minimum_level=1)         # Require trust level 1-3
```

---

## 🛠️ Utility Functions

```python
from core.utils.spam_detector import *

# Spam Detection
spam_score = calculate_spam_score(text)     # Returns 0-100
is_spam_bool = is_spam(text, threshold=60)  # Returns True/False

# Email Validation
is_temp = is_disposable_email(email)        # Check temp email services

# Duplicate Detection
is_dup = is_duplicate_content(text, user_id=1, time_window_hours=24)
save_content_hash(text, user_id=1)          # Save for future checks

# User Trust
trust_score = calculate_user_trust_score(user)  # 0-100
trust_level = get_user_trust_level(user)        # 0-3

# Frequency Checks
is_spamming = check_user_post_frequency(user_id, limit=10, time_window_minutes=10)

# Username Analysis
is_bot = is_suspicious_username(username)    # Detect bot patterns
```

---

## 🎯 Trust Levels

| Level | Name     | Email Verified | Daily Post Limit | Features Unlocked |
| ----- | -------- | -------------- | ---------------- | ----------------- |
| 0     | New      | ❌             | 0                | View only         |
| 1     | Verified | ✅             | 5                | Basic posting     |
| 2     | Active   | ✅             | 20               | Full access       |
| 3     | Trusted  | ✅             | 100              | Premium features  |

---

## 🔧 Admin Links

- **Blocked IPs**: `/admin/core/blockedip/`
- **Spam Reports**: `/admin/core/spamreport/`
- **Content Hashes**: `/admin/core/contenthash/`
- **User Trust**: `/admin/core/usertrustlevel/`

---

## ⚡ Rate Limit Suggestions

| Endpoint       | Suggested Rate |
| -------------- | -------------- |
| Registration   | `3/h` (IP)     |
| Login          | `5/15m` (IP)   |
| Password Reset | `3/h` (IP)     |
| Ask Question   | `10/h` (user)  |
| Post Job       | `5/h` (user)   |
| Submit Answer  | `20/h` (user)  |
| Send Message   | `30/h` (user)  |
| Post Review    | `10/h` (user)  |

---

## 🧪 Test Commands

```powershell
# Test spam detection (in Django shell)
python manage.py shell

from core.utils.spam_detector import *

# Test 1: Spam score
calculate_spam_score("BUY NOW CLICK HERE FREE MONEY!!!")
# Should return: 80-100

# Test 2: Disposable email
is_disposable_email("test@tempmail.com")
# Should return: True

# Test 3: User trust
from core.models import User
user = User.objects.first()
get_user_trust_level(user)
# Returns: 0, 1, 2, or 3
```

---

## 📊 Spam Score Thresholds

- **0-30**: Likely legitimate
- **31-59**: Suspicious (allow but flag)
- **60-79**: Probable spam (block)
- **80-100**: Definite spam (block + log)

---

## 🚨 Common Issues & Fixes

### Issue: Migrations fail

```powershell
mkdir logs
python manage.py migrate
```

### Issue: Rate limiting not working

Check `settings.py`:

```python
RATELIMIT_ENABLE = not DEBUG  # Disabled in DEBUG=True
```

### Issue: Honeypot visible to users

Add proper CSS:

```html
<input
  type="text"
  name="website"
  style="display:none !important; position: absolute; left: -9999px;"
  tabindex="-1"
  autocomplete="off"
/>
```

---

## 📖 Full Documentation

- **Implementation Plan**: `.agent/BOT_SPAM_PREVENTION_PLAN.md`
- **Setup Guide**: `.agent/SPAM_PREVENTION_COMPLETION_GUIDE.md`
- **Summary**: `.agent/SPAM_PREVENTION_SUMMARY.md`

---

## ✅ Deployment Checklist

- [ ] Create `logs/` directory
- [ ] Run migrations
- [ ] Add honeypot to all forms
- [ ] Apply decorators to views
- [ ] Test each protection mechanism
- [ ] Configure reCAPTCHA (optional)
- [ ] Set up daily cleanup cron
- [ ] Monitor spam reports in admin
- [ ] Review blocked IPs weekly

---

**Last Updated**: 2025-12-24  
**Version**: 1.0
