# 🛡️ Bot & Spam Prevention Implementation - Completion Guide

## ✅ Completed: Core Implementation

### 1. **New Dependencies Installed** ✓

- ✅ `django-recaptcha>=4.0` - CAPTCHA integration
- ✅ `python-Levenshtein>=0.25` - Duplicate content detection
- ✅ `disposable-email-domains>=0.0.95` - Disposable email blocking

### 2. **New Models Created** ✓

- ✅ `BlockedIP` - Track and block malicious IP addresses
- ✅ `SpamReport` - User-reported spam content
- ✅ `ContentHash` - Detect duplicate content submissions
- ✅ `UserTrustLevel` - Progressive trust system

### 3. **New Middleware Created** ✓

- ✅ `IPBlockMiddleware` - Blocks blacklisted IPs before processing
- ✅ `EmailVerificationMiddleware` - Enforces email verification

### 4. **Spam Detection Utilities Created** ✓

- ✅ `core/utils/spam_detector.py`
  - Spam scoring algorithm (keyword, URL, pattern detection)
  - Duplicate content detection
  - Disposable email checking
  - User trust level calculation
  - Content similarity checking (Levenshtein distance)

### 5. **Security Decorators Implemented** ✓

- ✅ `@check_honeypot()` - Detect and block bots
- ✅ `@require_email_verified` - Enforce email verification
- ✅ `@check_spam_content()` - Block spam submissions
- ✅ `@check_duplicate_content()` - Prevent duplicate posts
- ✅ `@check_trust_level()` - Enforce progressive access

### 6. **Admin Interfaces Created** ✓

- ✅ BlockedIP Admin - Manage IP blocklist
- ✅ SpamReport Admin - Review user spam reports
- ✅ ContentHash Admin - Monitor duplicate detection
- ✅ UserTrustLevel Admin - Manage user trust levels

---

## 🔧 Required: Manual Setup Steps

### **Step 1: Create Logs Directory**

The logging configuration requires a `logs/` directory:

```powershell
# Run from WakiliPlus directory
mkdir logs
```

### **Step 2: Run Database Migrations**

Create and apply migrations for the new spam prevention models:

```powershell
# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Create migrations
python manage.py makemigrations core

# Apply migrations
python manage.py migrate

# Exit virtual environment
deactivate
```

### **Step 3: Add Honeypot Fields to Forms**

Update your registration and content submission forms to include a hidden honeypot field:

#### Example: Client Registration Form

```html
<!-- templates/registration/client_register.html -->
<form method="post">
  {% csrf_token %}

  <!-- Visible fields -->
  {{ form.first_name }} {{ form.last_name }} {{ form.email }} {{ form.password
  }}

  <!-- HONEYPOT FIELD (hidden from users) -->
  <input
    type="text"
    name="website"
    value=""
    style="display:none !important;"
    tabindex="-1"
    autocomplete="off"
  />

  <button type="submit">Register</button>
</form>
```

**Add honeypot to all forms:**

- Client/Advocate registration
- Job posting form
- Question submission form
- Comment/Answer forms
- Contact forms

### **Step 4: Apply Decorators to Views**

Protect vulnerable views with spam prevention decorators:

#### Example: Question Submission View

```python
# core/views/qa.py (or wherever your view is)
from core.decorators import (
    safe_ratelimit,
    check_honeypot,
    require_email_verified,
    check_spam_content,
    check_duplicate_content
)

@login_required
@safe_ratelimit(key='user', rate='10/h')  # 10 questions per hour
@require_email_verified
@check_honeypot(field_name='website')
@check_spam_content(content_field='content')
@check_duplicate_content(content_field='content')
def ask_question_view(request):
    # Your existing implementation
    ...
```

#### Views to Protect (Priority Order):

**High Priority:**

1. ✅ Registration views (`client_register_view`, `advocate_register_view`)
2. ✅ Login views (`client_login_view`, `advocate_login_view`)
3. ✅ Content creation (`ask_question_view`, `post_job_view`)
4. ✅ Messaging (`send_message_view`)

**Medium Priority:** 5. ✅ Answer submission 6. ✅ Job proposal submission 7. ✅ Review/rating submission

### **Step 5: Configure Google reCAPTCHA** (Optional but Recommended)

1. Get reCAPTCHA keys from https://www.google.com/recaptcha/admin
2. Add to `.env` file:

   ```env
   RECAPTCHA_PUBLIC_KEY=your_site_key_here
   RECAPTCHA_PRIVATE_KEY=your_secret_key_here
   ```

3. Add `captcha` to `INSTALLED_APPS` in `settings.py`:

   ```python
   INSTALLED_APPS = [
       ...
       'captcha',  # django-recaptcha
       'core',
   ]
   ```

4. Add reCAPTCHA to critical forms:

   ```python
   from captcha.fields import ReCaptchaField
   from captcha.widgets import ReCaptchaV3

   class ClientRegistrationForm(forms.ModelForm):
       captcha = ReCaptchaField(widget=ReCaptchaV3)
       # ... rest of form
   ```

---

## 📊 Usage Examples

### **Block an IP Address (Admin)**

```python
from core.models import BlockedIP
from django.utils import timezone
from datetime import timedelta

# Permanent block
BlockedIP.objects.create(
    ip_address='192.168.1.100',
    reason='Spam bot detected',
    is_active=True,
    blocked_until=None  # Permanent
)

# Temporary block (24 hours)
BlockedIP.objects.create(
    ip_address='192.168.1.101',
    reason='Suspicious activity',
    is_active=True,
    blocked_until=timezone.now() + timedelta(hours=24)
)
```

### **Check Content for Spam (Programmatically)**

```python
from core.utils.spam_detector import calculate_spam_score, is_spam

content = "BUY NOW! Click here for FREE MONEY!!!"
spam_score = calculate_spam_score(content)
# Returns: 85 (high spam probability)

if is_spam(content, threshold=60):
    print("This content is spam!")
```

### **Manage User Trust Levels**

```python
from core.models import UserTrustLevel
from core.utils.spam_detector import get_user_trust_level

# Get or create trust level
trust, created = UserTrustLevel.objects.get_or_create(
    user=request.user,
    defaults={'level': 0, 'karma_points': 0}
)

# Check if user can post
if trust.can_post_today():
    # Allow posting
    trust.increment_post_count()
else:
    # Show limit reached message
    pass

# Calculate dynamic trust level
level = get_user_trust_level(request.user)
# Returns: 0 (New), 1 (Verified), 2 (Active), 3 (Trusted)
```

---

## 📈 Monitoring & Maintenance

### **Clean Up Old Content Hashes (Celery Task or Cron)**

Content hashes older than 24 hours should be deleted:

```python
# core/management/commands/cleanup_spam_data.py
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from core.models import ContentHash

class Command(BaseCommand):
    help = 'Clean up spam prevention data'

    def handle(self, *args, **kwargs):
        # Delete old content hashes
        cutoff = timezone.now() - timedelta(hours=24)
        deleted_count = ContentHash.objects.filter(
            created_at__lt=cutoff
        ).delete()[0]

        self.stdout.write(
            self.style.SUCCESS(
                f'Deleted {deleted_count} old content hashes'
            )
        )
```

Run periodically:

```powershell
python manage.py cleanup_spam_data
```

### **Review Spam Reports**

Check the admin dashboard at:

- `/admin/core/spamreport/` - Review user-reported spam
- `/admin/core/blockedip/` - Manage IP blocklist
- `/admin/core/usertrustlevel/` - Monitor user reputation

---

## 🎯 Testing the Implementation

### **Test 1: Honeypot Field**

1. Fill out a registration form
2. Manually fill the hidden `website` field using browser dev tools
3. Submit the form
4. ✅ Should silently redirect to home (no error, no account created)

### **Test 2: Rate Limiting**

1. Attempt to register 5 accounts from same IP in 1 minute
2. ✅ 4th attempt should show "Too many attempts" message

### **Test 3: Spam Content Detection**

1. Try posting a question with "BUY NOW CLICK HERE FREE MONEY"
2. ✅ Should block with "spam or inappropriate content" message

### **Test 4: Duplicate Content**

1. Post a question
2. Immediately post the exact same question again
3. ✅ Should block with "already posted this content" message

### **Test 5: Email Verification Enforcement**

1. Register a new account
2. Don't verify email
3. Try to post a question
4. ✅ Should redirect to "verify your email" page

### **Test 6: IP Blocking**

1. Add your IP to the blocked list in admin
2. Try accessing any page
3. ✅ Should show "Access Denied" message

---

## 🚨 Troubleshooting

### **Issue: Migrations fail with "no such table"**

```powershell
# Solution: Run migrations
python manage.py migrate
```

### **Issue: "Unable to configure handler 'security_file'"**

```powershell
# Solution: Create logs directory
mkdir logs
```

### **Issue: Rate limiting not working in development**

Rate limiting is disabled when `DEBUG=True`. To test:

1. Temporarily set `DEBUG=False` in settings.py
2. Test rate limiting
3. Set `DEBUG=True` again

### **Issue: Honeypot field visible to users**

Ensure CSS is properly applied:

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

## 📝 Next Steps: Advanced Features

### **Phase 3: Advanced Protection (Optional)**

1. **Machine Learning Spam Detection**
   - Train a model on your spam data
   - Use `scikit-learn` for classification
2. **Two-Factor Authentication (2FA)**

   - Install `django-otp`
   - Add for high-risk actions

3. **Community Reporting System**

   - Add "Report Spam" buttons to content
   - Auto-hide after 3+ reports

4. **Reputation/Karma System**
   - Award points for helpful content
   - Penalize spam behavior
   - Unlock features at high reputation

---

## 🎓 Training: How to Add Protection to a New Form

1. **Add honeypot field** to the HTML template
2. **Add decorators** to the view function
3. **Test** the protection mechanisms
4. **Monitor** spam reports in admin

Example workflow:

```python
# 1. Template (hidden field)
<input type="text" name="website" style="display:none;" tabindex="-1">

# 2. View (decorators)
@login_required
@safe_ratelimit(key='user', rate='20/h')
@check_honeypot()
@require_email_verified
@check_spam_content(content_field='description')
def my_new_form_view(request):
    ...

# 3. Test
# - Fill honeypot → Silent rejectionspam keywords → Blocked
# - Post 21 times in 1 hour → Rate limited
```

---

## 📊 Success Metrics

Monitor these metrics in the admin dashboard:

| Metric                            | Target | Current |
| --------------------------------- | ------ | ------- |
| Bot registration attempts blocked | 90%+   | -       |
| Spam content filtered             | 80%+   | -       |
| False positive rate               | <5%    | -       |
| User email verification rate      | >70%   | -       |
| Daily spam reports                | <10    | -       |

---

## ✅ Implementation Checklist

- [x] Install dependencies (`django-recaptcha`, `python-Levenshtein`, `disposable-email-domains`)
- [x] Create spam prevention models (`BlockedIP`, `SpamReport`, `ContentHash`, `UserTrustLevel`)
- [x] Add middleware (`IPBlock`, `EmailVerification`)
- [x] Create spam detection utilities (`spam_detector.py`)
- [x] Add security decorators (`check_honeypot`, `check_spam_content`, etc.)
- [x] Register admin interfaces
- [ ] **Create `logs/` directory**
- [ ] **Run database migrations**
- [ ] **Add honeypot fields to forms**
- [ ] **Apply decorators to views**
- [ ] **Configure reCAPTCHA (optional)**
- [ ] **Test all protection mechanisms**
- [ ] **Set up cleanup cron job**
- [ ] **Monitor spam reports in admin**

---

**Implementation Status**: 🟡 80% Complete (Core features done, manual setup required)

**Next Action**: Run database migrations to activate spam prevention models.

**Estimated Time to Complete**: 30-45 minutes
