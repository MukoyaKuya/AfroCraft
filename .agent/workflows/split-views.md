---
description: How to safely split views.py into modules
---

# Splitting Views.py Into Modules

This workflow ensures zero downtime and no breaking changes when refactoring the monolithic views.py file.

## Current State

- `core/views.py` is ~2,400 lines with all view functions
- `core/urls.py` imports views as `from . import views`

## Target State

```
core/
├── views/
│   ├── __init__.py     # Re-exports ALL views for backward compatibility
│   ├── auth.py         # Login, register, logout, password reset
│   ├── dashboard.py    # Dashboard, profile, settings
│   ├── lawyers.py      # Directory, detail, save
│   ├── appointments.py # Booking, checkout, payments
│   ├── jobs.py         # Jobs board, proposals, reviews
│   ├── qa.py           # Questions, answers
│   ├── messaging.py    # Inbox, conversations
│   └── misc.py         # Articles, trivia, law firms
└── views.py            # KEEP (optional, for gradual migration)
```

## Step-by-Step Process

### Phase 1: Create Package Structure

// turbo

1. Create the views directory:

```bash
mkdir core/views
```

// turbo 2. Create empty `__init__.py`:

```bash
touch core/views/__init__.py
```

3. In `core/views/__init__.py`, import everything from the old views.py:

```python
# core/views/__init__.py
# Temporary: Import all from legacy views.py
from core.views_legacy import *
```

4. Rename old views.py to views_legacy.py:

```bash
mv core/views.py core/views_legacy.py
```

5. Test that everything still works:

```bash
python manage.py check
python manage.py runserver
```

### Phase 2: Extract Auth Views (First Module)

1. Create `core/views/auth.py` with these functions:

   - `client_register_view`
   - `client_login_view`
   - `advocate_register_view`
   - `advocate_login_view`
   - `consultant_register_view`
   - `consultant_login_view`
   - `advocate_profile_setup_view`
   - `consultant_profile_setup_view`
   - `logout_view`
   - `password_reset_request_view`
   - `password_reset_done_view`
   - `password_reset_confirm_view`
   - `password_reset_complete_view`

2. Add necessary imports at top of auth.py

3. Update `__init__.py`:

```python
from core.views.auth import (
    client_register_view,
    client_login_view,
    # ... etc
)
# Import rest from legacy
from core.views_legacy import (
    home_view,
    lawyer_directory_view,
    # ... all other functions
)
```

4. Remove the moved functions from views_legacy.py

5. Test thoroughly

### Phase 3: Extract Dashboard Views

1. Create `core/views/dashboard.py`:

   - `dashboard_view`
   - `edit_profile_view`
   - `client_edit_profile_view`
   - `saved_lawyers_view`
   - `advocate_analytics_view`
   - `notifications_view`
   - `mark_notification_read_view`
   - `mark_all_notifications_read_view`

2. Update `__init__.py` to import from dashboard.py

3. Remove from views_legacy.py, test

### Phase 4: Extract Remaining Modules

Continue this pattern for:

- `lawyers.py` (directory, detail, save, toggle)
- `appointments.py` (booking, checkout, payments, calendar)
- `jobs.py` (jobs board, proposals, reviews)
- `qa.py` (questions, answers, upvotes)
- `messaging.py` (inbox, conversations)
- `misc.py` (articles, trivia, law firms, home)

### Phase 5: Cleanup

1. Delete `views_legacy.py` once empty
2. Verify all imports in `__init__.py` work
3. Run full test suite

## Key Rules

1. **Never break imports**: `from . import views` must always work
2. **One module at a time**: Extract, test, commit, repeat
3. **Keep **init**.py updated**: It must export ALL view functions
4. **Test after each extraction**: `python manage.py check`
5. **Commit after each phase**: Easy rollback if issues arise

## Common Imports for Each Module

```python
# Standard imports needed in most modules
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.db.models import Q, Count

# Core models
from core.models import User, LawyerProfile, Notification
# Add other models as needed per module
```

## Estimated Time

- Phase 1 (Setup): 10 minutes
- Phase 2 (Auth): 20 minutes
- Phases 3-4 (Each module): 15-20 minutes each
- Phase 5 (Cleanup): 10 minutes
- **Total: ~2-3 hours with testing**

## Rollback Plan

If anything breaks:

1. Rename `views_legacy.py` back to `views.py`
2. Delete the `views/` directory
3. Everything returns to normal
