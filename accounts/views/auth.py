import logging

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit

from accounts.email_verification import send_verification_email
from accounts.views.utils import _get_request_id
from common.decorators import check_honeypot
from community.emails import EmailService
from identity.forms import ClientRegistrationForm, CreatorRegistrationForm
from users.models import User

logger = logging.getLogger(__name__)


@ratelimit(key='ip', rate='5/m', block=True)
@check_honeypot()
def client_register_view(request):
    """Client registration using Form-based validation."""
    request_id = _get_request_id(request)

    if request.user.is_authenticated:
        logger.info("Client register (already authenticated) user=%s request_id=%s", request.user.username, request_id)
        return redirect('creators_directory')

    if request.method == 'POST':
        form = ClientRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.role = User.Role.CLIENT
            user.save()

            send_verification_email(user, request)

            user.backend = 'django.contrib.auth.backends.ModelBackend'
            login(request, user)
            EmailService.send_welcome_email(user)
            logger.info(
                "Client registered username=%s email=%s request_id=%s",
                user.username, user.email, request_id,
            )
            messages.info(request, 'Please check your email to verify your account.')
            return redirect('creators_directory')
        else:
            errors = form.errors.as_text()
            logger.warning(
                "Client registration form invalid errors=%s request_id=%s",
                errors[:500], request_id,
            )
            return render(request, 'auth/client_register.html', {'form': form, 'error': errors})

    return render(request, 'auth/client_register.html', {'form': ClientRegistrationForm()})


@ratelimit(key='ip', rate='5/m', block=True)
@check_honeypot()
def creator_register_view(request):
    """Creator registration using Form-based validation."""
    request_id = _get_request_id(request)

    if request.user.is_authenticated:
        logger.info("Creator register (already authenticated) user=%s request_id=%s", request.user.username, request_id)
        return redirect('creators_directory')

    if request.method == 'POST':
        form = CreatorRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.role = User.Role.CREATOR
            user.save()

            send_verification_email(user, request)

            user.backend = 'django.contrib.auth.backends.ModelBackend'
            login(request, user)
            EmailService.send_welcome_email(user)
            logger.info(
                "Creator registered username=%s email=%s request_id=%s",
                user.username, user.email, request_id,
            )
            messages.info(request, 'Please check your email to verify your account.')
            return redirect('creator_profile_setup')
        else:
            errors = form.errors.as_text()
            logger.warning(
                "Creator registration form invalid errors=%s request_id=%s",
                errors[:500], request_id,
            )
            return render(request, 'auth/creator_register.html', {'form': form, 'error': errors})

    return render(request, 'auth/creator_register.html', {'form': CreatorRegistrationForm()})


@ratelimit(key='ip', rate='5/m', block=True)
@check_honeypot()
def client_login_view(request):
    """Client login."""
    request_id = _get_request_id(request)

    if request.user.is_authenticated:
        logger.info("Client login (already authenticated) user=%s request_id=%s", request.user.username, request_id)
        return redirect('creators_directory')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()

        user = authenticate(request, username=username, password=request.POST.get('password', ''))

        if user is not None:
            if user.role == User.Role.CLIENT:
                login(request, user)
                logger.info("Client login success username=%s request_id=%s", username, request_id)
                return redirect('creators_directory')
            else:
                logger.warning("Client login wrong role username=%s role=%s request_id=%s", username, user.role, request_id)
                return render(request, 'auth/client_login.html',
                            {'error': 'This account is registered as a creator. Please use creator login.'})
        else:
            logger.warning("Client login failed username=%s request_id=%s", username, request_id)
            return render(request, 'auth/client_login.html',
                        {'error': 'Invalid username or password'})

    return render(request, 'auth/client_login.html')


@ratelimit(key='ip', rate='5/m', block=True)
@check_honeypot()
def creator_login_view(request):
    """Creator login."""
    request_id = _get_request_id(request)

    if request.user.is_authenticated:
        logger.info("Creator login (already authenticated) user=%s request_id=%s", request.user.username, request_id)
        return redirect('creators_directory')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()

        user = authenticate(request, username=username, password=request.POST.get('password', ''))

        if user is not None:
            if user.is_agency_admin:
                login(request, user)
                logger.info("Agency admin login success username=%s request_id=%s", username, request_id)
                return redirect('agency_dashboard')
            if user.role == User.Role.CREATOR:
                login(request, user)
                logger.info("Creator login success username=%s request_id=%s", username, request_id)
                if hasattr(user, 'creator_profile'):
                    return redirect('creators_directory')
                else:
                    return redirect('creator_profile_setup')
            else:
                logger.warning("Creator login wrong role username=%s role=%s request_id=%s", username, user.role, request_id)
                return render(request, 'auth/creator_login.html',
                            {'error': 'This account is not registered as a creator. Please check your login details.'})
        else:
            logger.warning("Creator login failed username=%s request_id=%s", username, request_id)
            return render(request, 'auth/creator_login.html',
                        {'error': 'Invalid username or password'})

    return render(request, 'auth/creator_login.html')


@require_POST
def logout_view(request):
    """Logout user."""
    logout(request)
    return redirect('creators_directory')
