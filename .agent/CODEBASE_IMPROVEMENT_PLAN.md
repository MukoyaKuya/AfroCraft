# Deep Analysis & Implementation Plan: Codebase Stabilization & Improvement

## 1. Deep Analysis: Why Change things?

The goal is to maintain a "seamless" production experience while enabling structured improvements. We have identified three distinct categories of work.

### A. The "God Class" Risk (`core/models.py`)

- **Current State:** The `core/models.py` file is massive (~2000 lines). It contains logic for Users, Payments, Content, Law Firms, and Gamification.
- **Risk:** This violates the **Single Responsibility Principle**. A change to the _Payment_ logic requires editing the same file as _User_ logic, increasing the chance of accidental merge conflicts or regression bugs.
- **Why Change:** Splitting this into `models/users.py`, `models/finance.py`, etc., makes the code modular and testable.
- **Why Wait:** This is a **BREAKING CHANGE**. Every file in the system that does `from core.models import User` (which is almost every file) would need to be updated. Doing this now, while fixing production bugs, runs a high risk of downtime.
- **Verdict:** **DEFER** until the system is stable.

### B. Performance Bottlenecks (The "Hidden" Slowdown)

- **Current State:** The main feed (`wakili_hub_view`) uses `prefetch_related('votes')`.
- **The Issue:** If a post has 5,000 likes:
  1.  Django loads 5,000 User objects into memory for _each_ post on the feed.
  2.  The server validates if `current_user` is in that list of 5,000.
  3.  This causes massive memory spikes and latency as the platform scales.
- **Why Change:** We can use an SQL `Exists` subquery to simply ask the database (True/False) without loading any User objects.
- **Verdict:** **PRIORITY 1 (High Impact, Low Risk)**. This makes the site feel faster immediately.

### C. Reliability & "Flakiness" (Media Handling)

- **Current State:** We fixed the Q&A image loading, but raw `{{ user.profile_image.url }}` calls likely exist in other templates (Dashboard, Profile Edit, Admin).
- **The Issue:** These will break whenever we deploy to Production (Google Cloud Storage) vs. Local (FileSystem).
- **Why Change:** Consistency. Users shouldn't see broken images in their private dashboards.
- **Verdict:** **PRIORITY 2 (Medium Impact, Low Risk)**.

---

## 2. Structured Implementation Plan

We will execute this in **Phases** to ensure safety.

### Phase 1: Performance Optimization (The "Quick Win")

**Objective:** Make the Feed/Hub load instantly, regardless of how many likes a post has.

1.  **Modify `core/views/qa.py`**:
    - Remove `prefetch_related('votes')`.
    - Add `is_liked=Exists(...)` annotation.
2.  **Update Template**:
    - Change `{% if user in question.votes.all %}` to `{% if question.is_liked %}`.
3.  **Verify**: Check that no extra queries are fired.

### Phase 2: System-Wide Reliability

**Objective:** Eliminate broken images everywhere.

1.  **Audit Templates**: Search for all instances of `.url` or `.profile_image`.
2.  **Apply Filter**: Replace them with `|profile_image_or_default`.

### Phase 3: Structural Refactoring (Future)

**Objective:** Modularize the codebase.

- _Scheduled for a dedicated maintenance window, not during active troubleshooting._

---

## 3. Immediate Action Item (Safe Step)

We will begin with **Phase 1 (Performance)**. It requires changing only one View function and one Template, with zero risk of breaking imports or database schemas.
