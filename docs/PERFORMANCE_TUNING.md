# Ujuzi.Space Performance Tuning

**Performance Optimization Guide**

---

## 🚀 Performance Overview

### Performance Targets

| Metric | Target | Current | Status |
|--------|--------|---------|--------|
| **Page Load** | < 2s | 1.5s | ✅ |
| **API Response** | < 200ms | 150ms | ✅ |
| **Database Query** | < 100ms | 50ms | ✅ |
| **Cache Hit Rate** | > 80% | 85% | ✅ |
| **Error Rate** | < 1% | 0.5% | ✅ |

---

## 📊 Performance Metrics

### Application Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| **P50 Response Time** | Median response time | < 100ms |
| **P95 Response Time** | 95th percentile | < 500ms |
| **P99 Response Time** | 99th percentile | < 1s |
| **Error Rate** | Failed requests | < 1% |
| **Cache Hit Rate** | Cache hits | > 80% |

### Database Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| **Query Count** | Queries per request | < 20 |
| **Query Time** | Total query time | < 100ms |
| **Connection Pool** | Active connections | < 80% capacity |
| **Index Usage** | Indexed queries | > 95% |

---

## 🔧 Optimization Techniques

### Database Optimization

#### Indexing

```python
# profiles/models.py — CreatorProfile.Meta (excerpt)
indexes = [
    models.Index(fields=['city', 'skill_category'], name='creator_city_practice_idx'),
    models.Index(fields=['is_verified', '-rating'], name='creator_verified_rating_idx'),
    models.Index(fields=['city', 'is_verified', '-rating'], name='creator_city_verif_rate_idx'),
    models.Index(fields=['skill_category', 'is_verified', '-rating'], name='creator_pract_verif_rate_idx'),
    models.Index(fields=['is_sponsored', 'sponsorship_expiry'], name='creator_sponsored_idx'),
]
```

(Some index names keep a historical `practice` fragment; they are internal identifiers only.)

#### Query Optimization

```python
# Use select_related for foreign keys
creators = CreatorProfile.objects.filter(
    city='NAIROBI',
    is_verified=True,
).select_related('user').order_by('-rating')

# Appointment.creator is a FK to CreatorProfile
appointments = Appointment.objects.filter(
    client=request.user,
).select_related('creator__user')

# Use exists for existence checks
if Appointment.objects.filter(client=request.user, status='CONFIRMED').exists():
    ...
```

The creator directory query lives in `profiles/selectors.py` (`get_creator_directory_queryset`) and already applies `select_related("user")` plus a sponsored-first ordering.

#### Connection Pooling

```python
# Database configuration
DATABASES = {
    'default': dj_database_url.config(
        conn_max_age=600,  # 10 minutes
        conn_health_checks=True,
    )
}
```

---

### Caching Optimization

#### Cache Configuration

```python
# Redis cache configuration
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': REDIS_URL,
        'TIMEOUT': 300,  # 5 minutes
    }
}
```

#### Directory Cache Invalidation (version keys)

Directory caches are invalidated by bumping a version key rather than deleting key patterns:

```python
# profiles/services.py
def invalidate_creator_directory_cache():
    """Invalidate creator directory and discovery-count caches."""
    try:
        cache.incr(DIRECTORY_CACHE_VERSION_KEY)
    except ValueError:
        cache.set(DIRECTORY_CACHE_VERSION_KEY, 2, timeout=None)
    cache.delete(SERVICE_DISCOVERY_COUNTS_CACHE_KEY)
```

`invalidate_agency_directory_cache()` does the same for the agency directory. Both are called from signal handlers when `CreatorProfile` / `Agency` change. Cache profiling helpers live in `tools/profile_directory_cache.py`, `tools/profile_agency_cache.py`, `tools/profile_services_cache.py` and `tools/profile_service_detail_cache.py`.

---

### API Optimization

The REST API is Django Ninja (`/api/v1/`). List endpoints use limit/offset pagination:

```python
# api/routers/creators.py
@router.get("/", response=list[CreatorListOutput])
@paginate(LimitOffsetPagination)
def list_creators(request, skill_category: str | None = None, city: str | None = None):
    queryset = CreatorProfile.objects.select_related("user").filter(is_verified=True).order_by("-created_at", "-id")
    ...
```

`api/pagination.py` caps manual pagination at `MAX_PAGE_SIZE = 100` (default 50). Keep response schemas (`api/schemas.py`) narrow so only needed fields are serialised.

---

### Frontend Optimization

#### Static Files

```python
# WhiteNoise configuration
WHITENOISE_MAX_AGE = 31536000  # 1 year
WHITENOISE_MANIFEST_STRICT = not DEBUG
```

#### Image Optimization

```python
# Optimize images
from PIL import Image

def optimize_image(image_path, max_size=(800, 800)):
    with Image.open(image_path) as img:
        img.thumbnail(max_size)
        img.save(image_path, optimize=True, quality=85)
```

#### Lazy Loading

```javascript
// Lazy load images
document.addEventListener('DOMContentLoaded', () => {
    const images = document.querySelectorAll('img[data-src]');
    
    const imageObserver = new IntersectionObserver((entries, observer) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                const img = entry.target;
                img.src = img.dataset.src;
                img.removeAttribute('data-src');
                observer.unobserve(img);
            }
        });
    });
    
    images.forEach(img => imageObserver.observe(img));
});
```

---

## 🧪 Performance Testing

### Load Testing

```bash
# Install load-test dependencies
pip install -r requirements-loadtest.txt

# Seed data, then run the bundled Locust scenario (class UjuziUser).
# Start the app with LOAD_TEST_AI_MOCK=True so AI chat does not call providers.
DJANGO_SETTINGS_MODULE=config.settings.test python manage.py shell < scripts/seed_loadtest_data.py
locust -f scripts/loadtest_locust.py --host=http://localhost:8000
```

### Performance Budgets

```python
# Performance budgets
PERFORMANCE_BUDGETS = {
    'page_load': 2000,  # 2 seconds
    'api_response': 200,  # 200ms
    'database_query': 100,  # 100ms
    'cache_hit_rate': 80,  # 80%
    'error_rate': 1,  # 1%
}
```

---

## 📈 Monitoring

### Performance Monitoring

```python
# Add performance metrics
import time
from django.db import connection

def monitor_performance(view_func):
    def wrapper(request, *args, **kwargs):
        start_time = time.time()
        
        response = view_func(request, *args, **kwargs)
        
        duration = (time.time() - start_time) * 1000
        query_count = len(connection.queries)
        
        print(f"View: {view_func.__name__}")
        print(f"Duration: {duration:.2f}ms")
        print(f"Queries: {query_count}")
        
        return response
    
    return wrapper
```

### Query Profiling

```python
# django-silk is enabled only when ENABLE_PROFILING=True (local use)
# config/settings/base.py: INSTALLED_APPS.append('silk')
# config/urls.py (DEBUG only): /silk/
```

---

## 🛠️ Optimization Checklist

### Database

- [ ] Add indexes for frequently queried fields
- [ ] Use select_related for foreign keys
- [ ] Use prefetch_related for many-to-many
- [ ] Use only for specific fields
- [ ] Use exists for existence checks
- [ ] Implement connection pooling
- [ ] Use database read replicas

### Caching

- [ ] Cache frequently accessed data
- [ ] Implement cache invalidation
- [ ] Use cache warm-up
- [ ] Set appropriate cache timeouts
- [ ] Monitor cache hit rate

### API

- [ ] Implement pagination
- [ ] Use selective serialization
- [ ] Use compression
- [ ] Implement rate limiting

### Frontend

- [ ] Optimize images
- [ ] Use lazy loading
- [ ] Minify CSS/JS
- [ ] Use CDN
- [ ] Implement PWA

---

## 📚 Related Documentation

- [Testing Strategy](TESTING_STRATEGY.md) - Testing approach
- [Performance Testing](PERFORMANCE_TESTING.md) - Performance testing guide
- [Monitoring & Observability](MONITORING.md) - Monitoring setup

---

**Version:** 1.0.0  
**Last Updated:** January 2026  
**Maintained By:** Ujuzi.Space Engineering Team
