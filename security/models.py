import logging

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils import timezone

from common.encrypted_fields import EncryptedTextField
from security.validators import (
    validate_document_file,
)

logger = logging.getLogger(__name__)


class UserReport(models.Model):
    """
    Reports submitted by users against other users (e.g., Scams, Slow Progress).
    """
    class Category(models.TextChoices):
        SCAM = 'SCAM', 'Potential Scam / Fraud'
        SLOW_PROGRESS = 'SLOW_PROGRESS', 'Slow Progress / Ghosting'
        UNPROFESSIONAL = 'UNPROFESSIONAL', 'Unprofessional Behavior'
        OFFENSIVE = 'OFFENSIVE', 'Offensive Content'
        OTHER = 'OTHER', 'Other Issue'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending Review'
        INVESTIGATING = 'INVESTIGATING', 'Under Investigation'
        RESOLVED = 'RESOLVED', 'Resolved'
        DISMISSED = 'DISMISSED', 'Dismissed'

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='submitted_reports')
    reported_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reports_received')

    category = models.CharField(max_length=20, choices=Category.choices, default=Category.OTHER)
    description = models.TextField(help_text="Please provide detailed evidence.")
    evidence_file = models.FileField(upload_to='reports/evidence/', null=True, blank=True, validators=[validate_document_file], help_text="Screenshots or documents (optional)")

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    admin_notes = models.TextField(blank=True, help_text="Internal notes for admin resolution.")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "User Report"
        verbose_name_plural = "User Reports"
        ordering = ['-created_at']

    def __str__(self):
        return f"Report by {self.reporter.username} against {self.reported_user.username} ({self.get_status_display()})"


class AuditLog(models.Model):
    """
    Audit trail for security-sensitive actions.
    Logs all critical operations for compliance and forensics.
    """
    
    ACTION_CHOICES = [
        ('payment_initiated', 'Payment Initiated'),
        ('payment_completed', 'Payment Completed'),
        ('payment_failed', 'Payment Failed'),
        ('login', 'User Login'),
        ('login_failed', 'Failed Login Attempt'),
        ('logout', 'User Logout'),
        ('password_changed', 'Password Changed'),
        ('password_reset', 'Password Reset'),
        ('profile_updated', 'Profile Updated'),
        ('admin_action', 'Admin Action'),
        ('data_export', 'Data Export'),
        ('file_upload', 'File Upload'),
        ('role_change', 'Role Changed'),
        ('permission_change', 'Permission Changed'),
        ('security_event', 'Security Event'),
    ]
    
    user = models.ForeignKey(settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='audit_logs',
        help_text="User associated with the action"
    )
    action = models.CharField(
        max_length=50,
        choices=ACTION_CHOICES,
        db_index=True,
        help_text="Type of action performed"
    )
    resource_type = models.CharField(
        max_length=50,
        help_text="Type of resource affected (e.g., 'Payment', 'User')"
    )
    resource_id = models.CharField(
        max_length=100,
        help_text="ID of the resource affected"
    )
    details = models.JSONField(
        default=dict,
        help_text="Additional details about the action"
    )
    ip_address = models.GenericIPAddressField(
        help_text="Client IP address"
    )
    user_agent = EncryptedTextField(
        blank=True,
        help_text="User agent string from request (encrypted at rest — never used in queries)",
    )
    timestamp = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        help_text="When the action occurred"
    )
    
    class Meta:
        db_table = 'audit_log'
        verbose_name = 'Audit Log Entry'
        verbose_name_plural = 'Audit Log Entries'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['user', '-timestamp'], name='sec_audit_user_ts_idx'),
            models.Index(fields=['action', '-timestamp'], name='sec_audit_act_ts_idx'),
            models.Index(fields=['resource_type', 'resource_id'], name='sec_audit_res_idx'),
            models.Index(fields=['ip_address', '-timestamp'], name='sec_audit_ip_ts_idx'),
        ]
    
    def __str__(self):
        user_str = self.user.username if self.user else 'anonymous'
        return f"{self.action} by {user_str} on {self.timestamp}"


class BlockedIP(models.Model):
    """
    IP addresses blocked from accessing the platform.
    Supports both individual IPs and CIDR ranges.
    """
    ip_address = models.GenericIPAddressField(
        help_text="IP address to block (IPv4 or IPv6)"
    )
    reason = models.CharField(
        max_length=255,
        help_text="Reason for blocking this IP"
    )
    blocked_at = models.DateTimeField(auto_now_add=True)
    blocked_until = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Expiry time for block (null = permanent)"
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Whether this block is currently active"
    )
    blocked_by = models.ForeignKey(settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text="Admin who blocked this IP"
    )

    class Meta:
        verbose_name = "Blocked IP"
        verbose_name_plural = "Blocked IPs"
        ordering = ['-blocked_at']
        indexes = [
            models.Index(fields=['ip_address', 'is_active'], name='sec_blocked_ip_active_idx'),
        ]

    def __str__(self):
        return f"Blocked IP: {self.ip_address} ({self.reason})"

    @property
    def is_currently_blocked(self):
        """Check if block is still valid"""
        if not self.is_active:
            return False
        if self.blocked_until is None:
            return True  # Permanent block
        return timezone.now() < self.blocked_until


class SpamReport(models.Model):
    """
    User reports for spam/abusive content.
    Uses generic foreign keys to support any content type.
    """
    class ReportStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending Review'
        REVIEWED = 'REVIEWED', 'Reviewed'
        CONFIRMED = 'CONFIRMED', 'Confirmed Spam'
        REJECTED = 'REJECTED', 'Not Spam'

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='spam_reports_filed',
        help_text="User who filed the report"
    )
    
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')
    
    reason = models.TextField(
        help_text="Detailed reason for the spam report"
    )
    status = models.CharField(
        max_length=20,
        choices=ReportStatus.choices,
        default=ReportStatus.PENDING
    )
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='spam_reports_reviewed',
        help_text="Admin who reviewed this report"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Spam Report"
        verbose_name_plural = "Spam Reports"
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', '-created_at'], name='sec_spam_status_ts_idx'),
            models.Index(fields=['content_type', 'object_id'], name='sec_spam_content_idx'),
        ]

    def __str__(self):
        return f"Spam Report #{self.id} by {self.reporter.username} - {self.status}"


class ContentHash(models.Model):
    """
    Store hashes of content for duplicate detection.
    Automatically cleaned up after 24 hours.
    """
    content_hash = models.CharField(
        max_length=64,
        help_text="SHA-256 hash of normalized content"
    )
    user = models.ForeignKey(settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        help_text="User who posted this content"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Content Hash"
        verbose_name_plural = "Content Hashes"
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['content_hash', '-created_at'], name='sec_hash_val_ts_idx'),
            models.Index(fields=['user', '-created_at'], name='sec_hash_user_ts_idx'),
        ]

    def __str__(self):
        return f"Hash {self.content_hash[:12]}... by {self.user.username if self.user else 'Anonymous'}"
