"""
Audit logging service for security-sensitive actions.

Security owns the audit trail model, so the service that writes to it lives in
this app as the canonical implementation.
"""

import json
import logging

from django.conf import settings
from django.utils import timezone

from common.client_ip import get_client_ip

logger = logging.getLogger(__name__)


class AuditService:
    """Service for logging security-sensitive and compliance-relevant actions."""

    ACTION_PAYMENT_INITIATED = 'payment_initiated'
    ACTION_PAYMENT_COMPLETED = 'payment_completed'
    ACTION_PAYMENT_FAILED = 'payment_failed'
    ACTION_LOGIN = 'login'
    ACTION_LOGIN_FAILED = 'login_failed'
    ACTION_LOGOUT = 'logout'
    ACTION_PASSWORD_CHANGED = 'password_changed'
    ACTION_PASSWORD_RESET = 'password_reset'
    ACTION_PROFILE_UPDATED = 'profile_updated'
    ACTION_FILE_UPLOAD = 'file_upload'
    ACTION_ADMIN_ACTION = 'admin_action'
    ACTION_DATA_EXPORT = 'data_export'
    ACTION_ROLE_CHANGE = 'role_change'
    ACTION_PERMISSION_CHANGE = 'permission_change'

    @staticmethod
    def get_client_ip(request):
        return get_client_ip(request)

    @staticmethod
    def get_user_agent(request):
        if not request:
            return 'unknown'
        return request.META.get('HTTP_USER_AGENT', 'unknown')[:500]

    @staticmethod
    def log_action(request=None, action='', resource_type='', resource_id='',
                   details=None, level='info', user=None):
        try:
            if user is None and request:
                if request.user.is_authenticated:
                    user = request.user
                elif (
                    hasattr(request, "auth")
                    and request.auth
                    and hasattr(request.auth, "is_authenticated")
                    and request.auth.is_authenticated
                ):
                    user = request.auth

            ip_address = AuditService.get_client_ip(request)
            user_agent = AuditService.get_user_agent(request)
            log_data = {
                'timestamp': timezone.now().isoformat(),
                'action': action,
                'resource_type': resource_type,
                'resource_id': str(resource_id),
                'user_id': user.id if user else None,
                'username': user.username if user else 'anonymous',
                'ip_address': ip_address,
                'details': details or {},
            }

            log_msg = json.dumps(log_data)
            if level == 'critical':
                logger.critical("[AUDIT-CRITICAL] %s", log_msg)
            elif level == 'warning':
                logger.warning("[AUDIT-WARNING] %s", log_msg)
            else:
                logger.info("[AUDIT] %s", log_msg)

            if getattr(settings, 'ENABLE_AUDIT_DB_LOGGING', True):
                try:
                    from security.models import AuditLog

                    AuditLog.objects.create(
                        user=user,
                        action=action,
                        resource_type=resource_type,
                        resource_id=str(resource_id),
                        details=details or {},
                        ip_address=ip_address,
                        user_agent=user_agent,
                    )
                except Exception as exc:
                    logger.error("Failed to save audit log to database: %s", exc)
        except Exception as exc:
            logger.error("Error in audit logging: %s", exc)

    @staticmethod
    def log_payment(request=None, payment=None, status='', details=None):
        if not payment:
            return

        log_details = {
            'amount': str(payment.amount) if hasattr(payment, 'amount') else 'unknown',
            'method': str(payment.payment_method) if hasattr(payment, 'payment_method') else 'unknown',
            'status': status,
        }
        if details:
            log_details.update(details)

        AuditService.log_action(
            request=request,
            action=f'payment_{status}',
            resource_type='Payment',
            resource_id=payment.id if hasattr(payment, 'id') else 'unknown',
            details=log_details,
            level='warning' if status == 'failed' else 'info',
        )

    @staticmethod
    def log_login(request=None, user=None, success=True, error_msg=''):
        details = {'success': success}
        if error_msg:
            details['error'] = error_msg

        AuditService.log_action(
            request=request,
            action='login' if success else 'login_failed',
            resource_type='User',
            resource_id=user.id if user else 'unknown',
            details=details,
            level='warning' if not success else 'info',
        )

    @staticmethod
    def log_password_change(request=None, user=None, reason=''):
        AuditService.log_action(
            request=request,
            action='password_changed',
            resource_type='User',
            resource_id=user.id if user else 'unknown',
            details={'reason': reason},
            level='info',
        )

    @staticmethod
    def log_profile_update(request=None, user=None, changed_fields=None):
        AuditService.log_action(
            request=request,
            action='profile_updated',
            resource_type='User',
            resource_id=user.id if user else 'unknown',
            details={'changed_fields': changed_fields or {}},
            level='info',
        )

    @staticmethod
    def log_file_upload(request=None, user=None, filename='', file_size=0, file_type=''):
        AuditService.log_action(
            request=request,
            action='file_upload',
            resource_type='File',
            resource_id=filename,
            details={
                'filename': filename,
                'size_bytes': file_size,
                'file_type': file_type,
            },
            level='info',
        )

    @staticmethod
    def log_admin_action(request=None, admin_user=None, action_type='',
                         target_user=None, changes=None):
        AuditService.log_action(
            request=request,
            action='admin_action',
            resource_type='User' if target_user else 'System',
            resource_id=target_user.id if target_user else 'system',
            details={
                'admin_id': admin_user.id if admin_user else 'unknown',
                'action_type': action_type,
                'target_user_id': target_user.id if target_user else None,
                'changes': changes or {},
            },
            level='warning',
        )

    @staticmethod
    def log_security_event(request=None, event_type='', description='',
                           severity='medium'):
        severity_to_level = {
            'low': 'info',
            'medium': 'warning',
            'high': 'warning',
            'critical': 'critical',
        }
        AuditService.log_action(
            request=request,
            action='security_event',
            resource_type='Security',
            resource_id=event_type,
            details={
                'event_type': event_type,
                'description': description,
                'severity': severity,
            },
            level=severity_to_level.get(severity, 'warning'),
        )

    @staticmethod
    def log_resource_event(request=None, event_type='', resource_type='', resource_id='',
                           details=None, severity='low'):
        severity_to_level = {
            'low': 'info',
            'medium': 'warning',
            'high': 'warning',
            'critical': 'critical',
        }
        event_details = {
            'event_type': event_type,
            'severity': severity,
        }
        if details:
            event_details.update(details)

        AuditService.log_action(
            request=request,
            action='security_event',
            resource_type=resource_type,
            resource_id=resource_id,
            details=event_details,
            level=severity_to_level.get(severity, 'warning'),
        )
