"""
Email verification utilities for Ujuzi.Space accounts.
"""
import logging
import secrets
from hashlib import sha256

from django.conf import settings
from django.core import signing
from django.core.mail import send_mail
from django.core.signing import BadSignature, SignatureExpired
from django.utils.html import escape

from users.models import User

logger = logging.getLogger(__name__)
VERIFICATION_MAX_AGE_SECONDS = 24 * 60 * 60
_VERIFICATION_SALT = "accounts.email-verification"


def generate_verification_token():
    """Generate a secure random token for email verification."""
    return secrets.token_urlsafe(32)


def send_verification_email(user, request=None, *, recipient_email=None, purpose="signup"):
    """
    Send email verification link to the user.
    """
    recipient_email = (recipient_email or user.email).strip().lower()
    token = signing.dumps(
        {"user_id": user.pk, "email": recipient_email, "purpose": purpose, "nonce": generate_verification_token()},
        salt=_VERIFICATION_SALT,
        compress=True,
    )
    user.email_verification_token = sha256(token.encode("utf-8")).hexdigest()
    user.save(update_fields=['email_verification_token'])

    base_url = settings.PLATFORM_URL
    if not base_url and request and settings.DEBUG:
        base_url = request.build_absolute_uri('/').rstrip('/')

    verification_url = f"{base_url}/verify-email/{token}/"
    is_email_change = purpose == "email_change"
    subject = (
        f'Confirm your new {settings.PLATFORM_NAME} email'
        if is_email_change
        else f'Verify your {settings.PLATFORM_NAME} email'
    )
    platform_name = escape(settings.PLATFORM_NAME)
    greeting_name = escape(user.first_name or user.username)
    heading = "Confirm your new email address" if is_email_change else f"Welcome to {platform_name}!"
    instruction = (
        "Confirm this address to finish changing the email on your account."
        if is_email_change
        else "Verify your email address to finish setting up your account."
    )
    action_label = "Confirm Email Address" if is_email_change else "Verify My Email"

    html_message = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background: linear-gradient(135deg, #0A66C2, #0047AB); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }}
            .content {{ background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px; }}
            .btn {{ display: inline-block; background: #0A66C2; color: white; padding: 15px 30px; text-decoration: none; border-radius: 8px; font-weight: bold; margin: 20px 0; }}
            .footer {{ text-align: center; margin-top: 20px; color: #666; font-size: 12px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>{heading}</h1>
            </div>
            <div class="content">
                <p>Hi {greeting_name},</p>
                <p>{instruction}</p>

                <p style="text-align: center;">
                    <a href="{verification_url}" style="display: inline-block; background: #0A66C2; color: white; padding: 15px 30px; text-decoration: none; border-radius: 8px; font-weight: bold;">{action_label}</a>
                </p>

                <p>Or copy and paste this link into your browser:</p>
                <p style="word-break: break-all; background: #eee; padding: 10px; border-radius: 5px;">{verification_url}</p>

                <p><strong>This link will expire in 24 hours.</strong></p>

                <p>If you didn't create an account on {platform_name}, you can safely ignore this email.</p>

                <p>Best regards,<br>The {platform_name} Team</p>
            </div>
            <div class="footer">
                <p>{platform_name} — {escape(settings.PLATFORM_TAGLINE)}</p>
            </div>
        </div>
    </body>
    </html>
    """

    plain_message = f"""
    {heading}

    Hi {user.first_name or user.username},

    {instruction} Please use this link:
    {verification_url}

    This link expires in 24 hours.

    If you did not request this change, ignore this email and keep using your current address.

    - The {settings.PLATFORM_NAME} Team
    """

    try:
        from community.tasks import send_email_async

        send_email_async.delay(
            subject=subject,
            message=plain_message,
            recipient_list=[recipient_email],
            from_email=settings.DEFAULT_FROM_EMAIL,
            html_message=html_message,
        )
        logger.info("Verification email queued for user_id=%s", user.pk)
        return True
    except Exception:
        logger.exception("Verification email could not be queued for user_id=%s", user.pk)
        try:
            send_mail(
                subject,
                plain_message,
                settings.DEFAULT_FROM_EMAIL,
                [recipient_email],
                html_message=html_message,
                fail_silently=False,
            )
            return True
        except Exception:
            logger.exception("Synchronous verification email fallback failed for user_id=%s", user.pk)
            return False


def verify_email_token(token):
    """
    Verify the email verification token.
    """
    if not token:
        return None

    try:
        payload = signing.loads(
            token,
            salt=_VERIFICATION_SALT,
            max_age=VERIFICATION_MAX_AGE_SECONDS,
        )
        stored_token = sha256(token.encode("utf-8")).hexdigest()
        user = User.objects.get(email_verification_token=stored_token)
        if payload.get("user_id") != user.pk:
            return None
        purpose = payload.get("purpose")
        target_email = payload.get("email", "").strip().lower()
        if purpose == "email_change":
            if not target_email or User.objects.filter(email__iexact=target_email).exclude(pk=user.pk).exists():
                return None
            user.email = target_email
        elif purpose != "signup":
            return None
    except (BadSignature, SignatureExpired):
        # Accept legacy raw tokens during the deployment transition. Tokens
        # issued by this version are signed, hashed at rest, and expire.
        try:
            user = User.objects.get(email_verification_token=token)
        except User.DoesNotExist:
            return None
    except User.DoesNotExist:
        return None

    try:
        user.is_email_verified = True
        user.email_verification_token = None
        user.save(update_fields=['is_email_verified', 'email_verification_token'])
        return user
    except Exception:
        logger.exception("Could not finalize email verification for user_id=%s", user.pk)
        return None
