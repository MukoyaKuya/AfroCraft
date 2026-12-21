"""
Logging utilities with PII sanitization and structured production formatting.
"""
import json
import logging
import traceback
from datetime import UTC, datetime


class JSONFormatter(logging.Formatter):
    """Format log records as newline-delimited JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "message": record.getMessage(),
        }

        if record.exc_info and record.exc_info[0] is not None:
            payload["exception"] = {
                "type": record.exc_info[0].__name__,
                "value": str(record.exc_info[1]),
                "traceback": traceback.format_exception(*record.exc_info),
            }
        elif record.exc_text:
            payload["exception"] = record.exc_text

        for key, value in record.__dict__.items():
            if key not in (
                "args", "asctime", "created", "exc_info", "exc_text",
                "filename", "funcName", "levelname", "levelno", "lineno",
                "message", "module", "msecs", "msg", "name", "pathname",
                "process", "processName", "relativeCreated", "stack_info",
                "thread", "threadName",
            ):
                try:
                    json.dumps({key: value})
                    payload[key] = value
                except (TypeError, ValueError):
                    payload[key] = str(value)

        return json.dumps(payload, default=str, ensure_ascii=False)


def sanitize_phone_number(phone):
    """Sanitize phone number for logging."""
    if not phone:
        return "***"

    phone_str = str(phone).strip()
    if len(phone_str) < 6:
        return "***"

    return phone_str[:3] + "****" + phone_str[-4:]


def sanitize_email(email):
    """Sanitize email for logging."""
    if not email or '@' not in str(email):
        return "***@***.com"

    email_str = str(email)
    local, domain = email_str.split('@', 1)

    if len(local) > 2:
        return local[0] + "***" + local[-1] + "@" + domain
    return "***@" + domain


def sanitize_transaction_code(code):
    """Sanitize transaction code for logging."""
    if not code:
        return "***"

    code_str = str(code)
    if len(code_str) < 6:
        return "***"

    return code_str[:3] + "***" + code_str[-3:]


def sanitize_name(name):
    """Sanitize a person's name for logging."""
    if not name:
        return "***"

    name_str = str(name).strip()
    parts = name_str.split()

    if len(parts) == 0:
        return "***"
    if len(parts) == 1:
        return parts[0][0] + "***"
    return " ".join([part[0] + "***" for part in parts])


def sanitize_ip_address(ip):
    """Sanitize IP address for logging."""
    if not ip:
        return "***.***.***.***"

    ip_str = str(ip)
    parts = ip_str.split('.')

    if len(parts) == 4:
        return f"{parts[0]}.{parts[1]}.***.***"

    return "***.***.***.***"


def sanitize_dict(data, sensitive_keys=None):
    """
    Sanitize dictionary by masking sensitive keys.
    """
    if sensitive_keys is None:
        sensitive_keys = [
            'password', 'secret', 'token', 'api_key', 'phone', 'email',
            'phone_number', 'mpesa', 'transaction_code', 'credit_card',
            'ssn', 'national_id'
        ]

    if not isinstance(data, dict):
        return data

    sanitized = data.copy()

    for key, value in sanitized.items():
        key_lower = key.lower()

        for sensitive in sensitive_keys:
            if sensitive in key_lower:
                if 'phone' in key_lower:
                    sanitized[key] = sanitize_phone_number(value)
                elif 'email' in key_lower:
                    sanitized[key] = sanitize_email(value)
                elif 'transaction' in key_lower or 'code' in key_lower:
                    sanitized[key] = sanitize_transaction_code(value)
                else:
                    sanitized[key] = "***REDACTED***"
                break

    return sanitized


def get_safe_logger(name):
    """
    Get a logger with helper methods for safe logging.
    """
    logger = logging.getLogger(name)

    def safe_log(level, message, **kwargs):
        """Log with automatic PII sanitization."""
        safe_kwargs = {}
        for key, value in kwargs.items():
            key_lower = key.lower()

            if 'phone' in key_lower:
                safe_kwargs[key] = sanitize_phone_number(value)
            elif 'email' in key_lower:
                safe_kwargs[key] = sanitize_email(value)
            elif 'transaction' in key_lower or 'code' in key_lower:
                safe_kwargs[key] = sanitize_transaction_code(value)
            elif 'name' in key_lower and 'user' in key_lower:
                safe_kwargs[key] = sanitize_name(value)
            elif 'ip' in key_lower:
                safe_kwargs[key] = sanitize_ip_address(value)
            else:
                safe_kwargs[key] = value

        try:
            safe_message = message.format(**safe_kwargs)
            getattr(logger, level.lower())(safe_message)
        except Exception as exc:
            logger.error(f"Error formatting log message: {exc}")

    logger.safe_log = safe_log
    logger.safe_info = lambda msg, **kw: safe_log('info', msg, **kw)
    logger.safe_warning = lambda msg, **kw: safe_log('warning', msg, **kw)
    logger.safe_error = lambda msg, **kw: safe_log('error', msg, **kw)

    return logger


__all__ = [
    "JSONFormatter",
    "get_safe_logger",
    "sanitize_dict",
    "sanitize_email",
    "sanitize_ip_address",
    "sanitize_name",
    "sanitize_phone_number",
    "sanitize_transaction_code",
]
