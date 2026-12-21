from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

from accounts.email_verification import send_verification_email, verify_email_token


def verify_email_view(request, token):
    """Verify user's email address via token from email link."""
    user = verify_email_token(token)

    if user:
        messages.success(request, 'Your email has been verified successfully!')
        if request.user.is_authenticated:
            return redirect('dashboard')
        return redirect('client_login')
    else:
        messages.error(request, 'Invalid or expired verification link.')
        return redirect('home')


@login_required
def resend_verification_view(request):
    """Resend email verification link to the user."""
    user = request.user

    if user.is_email_verified:
        messages.info(request, 'Your email is already verified.')
        return redirect('dashboard')

    if send_verification_email(user, request):
        messages.success(request, 'Verification email sent! Please check your inbox.')
    else:
        messages.error(request, 'Failed to send verification email. Please try again later.')

    return redirect('dashboard')
