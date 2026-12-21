# Ujuzi.Space Refactoring Guide

**Code Improvement Procedures**

---

## 🔄 Refactoring Overview

### Refactoring Principles

1. **Small Steps** - Make small, incremental changes
2. **Test First** - Write tests before refactoring
3. **Commit Often** - Commit after each small change
4. **Review** - Get peer review for refactoring

---

## 🛠️ Refactoring Techniques

### Extract Method

**Before:**
```python
def calculate_rating(self):
    # Complex calculation
    ppt_stats = self.creator_appointments.filter(review__isnull=False).aggregate(
        avg=Avg('review__rating'), count=Count('id')
    )
    job_stats = self.user.assigned_jobs.filter(review__isnull=False).aggregate(
        avg=Avg('review__rating'), count=Count('id')
    )
    rec_stats = self.client_recommendations.aggregate(
        avg=Avg('rating'), count=Count('id')
    )
    # More complex logic
```

**After:**
```python
def calculate_rating(self):
    appointment_rating = self._calculate_appointment_rating()
    job_rating = self._calculate_job_rating()
    recommendation_rating = self._calculate_recommendation_rating()
    
    return self._weighted_average(
        [appointment_rating, job_rating, recommendation_rating]
    )

def _calculate_appointment_rating(self):
    # Extracted logic
    pass

def _calculate_job_rating(self):
    # Extracted logic
    pass

def _calculate_recommendation_rating(self):
    # Extracted logic
    pass
```

---

### Extract Class

**Before:**
```python
class CreatorProfile(models.Model):
    # 40+ fields
    # Rating, earnings and directory-query methods
```

**After** (the pattern used in this codebase — query logic moves to `selectors.py`, side effects to `services.py`):
```python
# profiles/models.py
class CreatorProfile(models.Model):
    # Fields and small properties only
    ...

# profiles/selectors.py
def calculate_creator_rating(creator_profile) -> tuple[float, int]: ...
def calculate_creator_earnings(creator_profile) -> dict: ...
def get_creator_directory_queryset(filters, *, now): ...

# profiles/services.py
def invalidate_creator_directory_cache(): ...
```

---

### Replace Conditional with Polymorphism

**Before:**
```python
def process_payment(payment):
    if payment.type == 'MPESA':
        # M-Pesa logic
    elif payment.type == 'WALLET':
        # Wallet logic
    elif payment.type == 'CARD':
        # Card logic
```

**After:**
```python
class PaymentProcessor:
    def process(self, payment):
        raise NotImplementedError

class MpesaProcessor(PaymentProcessor):
    def process(self, payment):
        # M-Pesa logic

class WalletProcessor(PaymentProcessor):
    def process(self, payment):
        # Wallet logic

class CardProcessor(PaymentProcessor):
    def process(self, payment):
        # Card logic
```

---

## 📋 Refactoring Checklist

### Code Quality

- [ ] Extract large methods
- [ ] Remove duplicate code
- [ ] Improve naming
- [ ] Add docstrings
- [ ] Add type hints
- [ ] Remove dead code
- [ ] Simplify conditionals
- [ ] Reduce nesting

### Performance

- [ ] Optimize queries
- [ ] Add indexes
- [ ] Implement caching
- [ ] Reduce N+1 queries
- [ ] Optimize algorithms

### Security

- [ ] Remove hardcoded secrets
- [ ] Add input validation
- [ ] Add permission checks
- [ ] Add logging
- [ ] Add error handling

---

## 🔄 Refactoring Process

### Step 1: Identify

1. Find code smells
2. Identify refactoring opportunities
3. Prioritize by impact

### Step 2: Plan

1. Create refactoring plan
2. Write tests
3. Estimate effort

### Step 3: Execute

1. Make small changes
2. Run tests after each change
3. Commit frequently

### Step 4: Review

1. Get peer review
2. Merge to main
3. Monitor for issues

---

## 📊 Refactoring Metrics

### Refactoring Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| **Code Duplication** | Duplicate code | < 5% |
| **Cyclomatic Complexity** | Complexity | < 10 |
| **Method Length** | Lines per method | < 50 |
| **Class Size** | Lines per class | < 500 |
| **Test Coverage** | Test coverage | > 80% |

---

## 📚 Related Documentation

- [Code Style Guide](CODE_STYLE_GUIDE.md) - Coding standards
- [Architecture Decision Records](ADR.md) - Architecture decisions
- [Developer Onboarding](DEVELOPER_ONBOARDING.md) - Getting started

---

**Version:** 1.0.0  
**Last Updated:** January 2026  
**Maintained By:** Ujuzi.Space Engineering Team
