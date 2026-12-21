# Ujuzi.Space Monitoring & Observability

**Logging, Metrics, and Alerting**

---

## 📊 Monitoring Overview

### Monitoring Stack

| Component | Tool | Purpose |
|-----------|------|---------|
| **Logging** | Cloud Logging / File | Application logging |
| **Metrics** | Cloud Monitoring | Performance metrics |
| **Tracing** | Cloud Trace | Request tracing |
| **Error Tracking** | Sentry | Error monitoring |
| **Alerting** | Cloud Monitoring | Alert notifications |

---

## 📝 Logging

### Log Structure

```json
{
    "timestamp": "2026-01-15T10:30:00Z",
    "level": "INFO",
    "logger": "profiles.views",
    "message": "Request processed",
    "request_id": "abc123",
    "user_id": 1,
    "ip_address": "192.168.1.1",
    "method": "GET",
    "path": "/api/v1/creators/",
    "status_code": 200,
    "response_time_ms": 50,
    "extra": {
        "query_params": {...},
        "response_size": 1024
    }
}
```

### Log Levels

| Level | Purpose | Example |
|-------|---------|---------|
| **DEBUG** | Development debugging | Query details |
| **INFO** | Normal operations | Request logs |
| **WARNING** | Warning conditions | Rate limiting |
| **ERROR** | Error conditions | Exceptions |
| **CRITICAL** | Critical conditions | System failures |

---

## 📈 Metrics

### Key Metrics

#### Application Metrics

| Metric | Type | Description |
|--------|------|-------------|
| `http_requests_total` | Counter | Total HTTP requests |
| `http_requests_duration_seconds` | Histogram | Request duration |
| `http_requests_failed_total` | Counter | Failed requests |
| `http_requests_by_method` | Counter | Requests by HTTP method |
| `http_requests_by_status` | Counter | Requests by status code |

#### Database Metrics

| Metric | Type | Description |
|--------|------|-------------|
| `database_connections_active` | Gauge | Active connections |
| `database_connections_idle` | Gauge | Idle connections |
| `database_queries_total` | Counter | Total queries |
| `database_queries_duration_seconds` | Histogram | Query duration |

#### Cache Metrics

| Metric | Type | Description |
|--------|------|-------------|
| `cache_hits_total` | Counter | Cache hits |
| `cache_misses_total` | Counter | Cache misses |
| `cache_size_bytes` | Gauge | Cache size |

#### Celery Metrics

| Metric | Type | Description |
|--------|------|-------------|
| `celery_tasks_total` | Counter | Total tasks |
| `celery_tasks_duration_seconds` | Histogram | Task duration |
| `celery_tasks_failed_total` | Counter | Failed tasks |
| `celery_workers_active` | Gauge | Active workers |

---

## 🔔 Alerting

### Alert Rules

#### Critical Alerts

| Alert | Condition | Severity | Action |
|-------|-----------|----------|--------|
| **Error Rate** | > 1% in 5 min | Critical | Page on-call |
| **Database Connections** | > 90% capacity | Critical | Page on-call |
| **Cache Miss Rate** | > 50% in 5 min | Critical | Investigate |
| **Celery Queue** | > 1000 pending | Critical | Scale workers |

#### Warning Alerts

| Alert | Condition | Severity | Action |
|-------|-----------|----------|--------|
| **Response Time** | > 5s in 5 min | Warning | Investigate |
| **CPU Usage** | > 80% in 10 min | Warning | Investigate |
| **Memory Usage** | > 80% in 10 min | Warning | Investigate |
| **Disk Usage** | > 80% | Warning | Clean up |

---

## 🛠️ Implementation

### Logging Configuration

```python
# config/settings/components/logging.py
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'json': {
            '()': 'common.logging_utils.JSONFormatter',
        },
        'verbose': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console_json': {
            'class': 'logging.StreamHandler',
            'formatter': 'json',
            'stream': 'ext://sys.stdout',
        },
        'security_console': {
            'class': 'logging.StreamHandler',
            'formatter': 'security',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['console_json'],
            'level': 'INFO',
        },
        'core': {
            'handlers': ['console_json'],
            'level': 'INFO',
        },
        'security': {
            'handlers': ['console_json'],
            'level': 'INFO',
        },
    },
}
```

### Request Logging Middleware

```python
# security/middleware.py
import logging
import time
import uuid

logger = logging.getLogger(__name__)

class RequestLoggingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = str(uuid.uuid4())
        request.request_id = request_id
        
        start_time = time.time()
        
        response = self.get_response(request)
        
        duration = (time.time() - start_time) * 1000
        
        log_data = {
            'request_id': request_id,
            'user_id': getattr(request.user, 'id', None),
            'ip_address': request.META.get('REMOTE_ADDR'),
            'method': request.method,
            'path': request.path,
            'status_code': response.status_code,
            'response_time_ms': duration,
        }
        
        logger.info('HTTP request completed', extra=log_data)
        
        return response
```

### Custom JSON Formatter

```python
# common/logging_utils.py
import json
import logging
from datetime import datetime

class JSONFormatter(logging.Formatter):
    def format(self, record):
        log_data = {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
        }
        
        if hasattr(record, 'request_id'):
            log_data['request_id'] = record.request_id
        
        if hasattr(record, 'user_id'):
            log_data['user_id'] = record.user_id
        
        return json.dumps(log_data)
```

---

## 📊 Monitoring Dashboard

### Key Dashboard Panels

1. **Request Rate**
   - Total requests per second
   - Requests by endpoint
   - Requests by method

2. **Response Time**
   - P50, P95, P99 latency
   - Slowest endpoints
   - Response time distribution

3. **Error Rate**
   - Total errors per second
   - Errors by type
   - Errors by endpoint

4. **Database**
   - Connection pool usage
   - Query count
   - Slow queries

5. **Cache**
   - Hit rate
   - Miss rate
   - Cache size

6. **Celery**
   - Task queue depth
   - Task duration
   - Failed tasks

---

## 🔍 Tracing

### Request Tracing

```python
# Add tracing headers
def add_tracing_headers(response, request):
    response['X-Request-ID'] = request.request_id
    return response
```

### Distributed Tracing

```python
# Sentry integration
import sentry_sdk
from sentry_sdk.integrations.django import DjangoIntegration

sentry_sdk.init(
    dsn=os.getenv('SENTRY_DSN'),
    integrations=[DjangoIntegration()],
    traces_sample_rate=0.1,
    send_default_pii=False,
)
```

---

## 📈 Performance Monitoring

### Performance Budgets

| Metric | Budget | Alert |
|--------|--------|-------|
| **Page Load** | < 2s | > 3s |
| **API Response** | < 200ms | > 500ms |
| **Database Query** | < 100ms | > 500ms |
| **Cache Hit Rate** | > 80% | < 60% |

### Performance Testing

```bash
# Run performance tests
python manage.py test --settings=config.settings.test \
  sitewide.tests.test_performance_budgets \
  --keepdb
```

---

## 🚨 Alert Channels

### Notification Channels

| Channel | Purpose | Configuration |
|---------|---------|---------------|
| **Email** | Critical alerts | SMTP |
| **Slack** | Team notifications | Webhook |
| **PagerDuty** | On-call alerts | API |
| **SMS** | Emergency alerts | Twilio |

---

## 📚 Related Documentation

- [Deployment Guide](DEPLOYMENT_GUIDE.md) - Deployment procedures
- [Disaster Recovery](DISASTER_RECOVERY.md) - Backup and recovery
- [Security Operations](SECURITY_OPERATIONS.md) - Security monitoring

---

**Version:** 1.0.0  
**Last Updated:** January 2026  
**Maintained By:** Ujuzi.Space Engineering Team
