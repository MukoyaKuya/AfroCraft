from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.contrib import messages
from django.shortcuts import resolve_url

from users.models import User


class AccountAdapter(DefaultAccountAdapter):
    def add_message(self, request, level, message_template, message_context=None, *args, **kwargs):
        if message_template == 'account/messages/logged_in.txt':
            user = request.user
            display = user.get_full_name() or user.username
            messages.add_message(
                request,
                level,
                f'Karibu sana, {display}! <span class="inline-block animate-party-popper">🎉</span>',
            )
            return
        super().add_message(request, level, message_template, message_context, *args, **kwargs)

    def get_login_redirect_url(self, request):
        user = request.user
        if user.is_authenticated:
            if user.is_creator:
                return resolve_url('creator_appointments')
            return resolve_url('creators_directory')
        return super().get_login_redirect_url(request)


class SocialAccountAdapter(DefaultSocialAccountAdapter):
    def pre_social_login(self, request, sociallogin):
        pass

    def save_user(self, request, sociallogin, form=None):
        user = super().save_user(request, sociallogin, form)

        if not user.pk:
            user.role = User.Role.CLIENT

        user.save()
        return user
