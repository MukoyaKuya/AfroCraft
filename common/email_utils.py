"""
Email utilities with security enhancements.
"""
import logging
import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import send_mail as django_send_mail

logger = logging.getLogger(__name__)


def sanitize_email_header(header_value):
    """
    Sanitize email header to prevent CRLF injection.
    """
    if not header_value:
        return ""

    header_str = str(header_value)

    if '\r' in header_str or '\n' in header_str:
        raise ValidationError(
            "Email header contains line breaks (potential injection attack)."
        )

    if '\x00' in header_str:
        raise ValidationError(
            "Email header contains null bytes (potential injection attack)."
        )

    sanitized = ''.join(
        char for char in header_str
        if char.isprintable() or char in (' ', '\t')
    )

    if len(sanitized) > 200:
        sanitized = sanitized[:200]

    return sanitized.strip()


def validate_email_address(email):
    """
    Validate email address format.
    """
    if not email:
        raise ValidationError("Email address cannot be empty.")

    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'

    if not re.match(email_pattern, email):
        raise ValidationError(f"Invalid email address: {email}")

    if len(email) > 254:
        raise ValidationError("Email address too long.")

    return True


def safe_send_mail(subject, message, recipient_list, from_email=None,
                   html_message=None, fail_silently=False):
    """
    Send email with security validations.
    """
    try:
        safe_subject = sanitize_email_header(subject)
    except ValidationError as exc:
        logger.error(f"Email subject validation failed: {exc}")
        if not fail_silently:
            raise
        return 0

    safe_recipients = []
    for email in recipient_list:
        try:
            validate_email_address(email)
            safe_email = sanitize_email_header(email)
            safe_recipients.append(safe_email)
        except ValidationError as exc:
            logger.error(f"Recipient email validation failed: {email} - {exc}")
            if not fail_silently:
                raise

    if not safe_recipients:
        logger.warning("No valid recipients after validation")
        return 0

    if from_email:
        try:
            validate_email_address(from_email)
            safe_from_email = sanitize_email_header(from_email)
        except ValidationError as exc:
            logger.error(f"From email validation failed: {exc}")
            safe_from_email = settings.DEFAULT_FROM_EMAIL
    else:
        safe_from_email = settings.DEFAULT_FROM_EMAIL

    try:
        return django_send_mail(
            subject=safe_subject,
            message=message,
            from_email=safe_from_email,
            recipient_list=safe_recipients,
            html_message=html_message,
            fail_silently=fail_silently
        )
    except Exception as exc:
        logger.error(f"Email sending failed: {exc}")
        if not fail_silently:
            raise
        return 0


def send_notification_email(user, subject, message, html_message=None):
    """
    Send notification email to a user with full validation.
    """
    if not user or not hasattr(user, 'email'):
        logger.error("Invalid user object for email notification")
        return False

    if not user.email:
        logger.warning(f"User {user.username} has no email address")
        return False

    try:
        count = safe_send_mail(
            subject=subject,
            message=message,
            recipient_list=[user.email],
            html_message=html_message,
            fail_silently=False
        )
        return count > 0
    except Exception as exc:
        logger.error(f"Failed to send notification to {user.username}: {exc}")
        return False
