import logging

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.shortcuts import redirect, render
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django_ratelimit.decorators import ratelimit

from accounts.views.utils import _get_request_id
from common.decorators import check_honeypot
from users.models import User

logger = logging.getLogger(__name__)


@ratelimit(key='ip', rate='5/m', method='POST', block=True)
@check_honeypot()
def password_reset_request_view(request):
    """Password reset request - enter email to receive reset link."""
    request_id = _get_request_id(request)

    if request.user.is_authenticated:
        logger.info("Password reset (already authenticated) user=%s request_id=%s", request.user.username, request_id)
        return redirect('dashboard')

    if request.method == 'POST':
        email = request.POST.get('email', '').strip()

        try:
            user = User.objects.get(email=email)
            token = default_token_generator.make_token(user)
            uid = urlsafe_base64_encode(force_bytes(user.pk))

            logger.info(
                "Password reset requested email=%s user=%s request_id=%s",
                email, user.username, request_id,
            )

            reset_link = request.build_absolute_uri(
                f'/password-reset/confirm/{uid}/{token}/'
            )

            subject = f'Reset Your {settings.PLATFORM_NAME} Password'
            message = f'''Hello {user.first_name},

You requested to reset your password for {settings.PLATFORM_NAME}.

Click the link below to set a new password:
{reset_link}

This link will expire in 24 hours.

If you didn't request this, you can safely ignore this email.

Best regards,
The {settings.PLATFORM_NAME} Team
'''
            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=True,
            )

        except User.DoesNotExist:
            logger.info("Password reset unknown email=%s request_id=%s", email, request_id)

        return redirect('password_reset_done')

    return render(request, 'auth/password_reset.html')


def password_reset_done_view(request):
    """Password reset email sent confirmation."""
    return render(request, 'auth/password_reset_done.html')


def password_reset_confirm_view(request, uidb64, token):
    """Password reset confirmation - enter new password."""
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        if request.method == 'POST':
            password = request.POST.get('password', '')
            password2 = request.POST.get('password2', '')

            if password != password2:
                return render(request, 'auth/password_reset_confirm.html', {
                    'error': 'Passwords do not match',
                    'validlink': True
                })

            try:
                validate_password(password, user)
            except ValidationError as e:
                return render(request, 'auth/password_reset_confirm.html', {
                    'error': ' '.join(e.messages),
                    'validlink': True
                })

            user.set_password(password)
            user.save()
            return redirect('password_reset_complete')

        return render(request, 'auth/password_reset_confirm.html', {'validlink': True})
    else:
        return render(request, 'auth/password_reset_confirm.html', {'validlink': False})


def password_reset_complete_view(request):
    """Password reset complete - success message."""
    return render(request, 'auth/password_reset_complete.html')
