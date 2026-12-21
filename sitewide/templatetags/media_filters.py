import re
from urllib.parse import quote

from django import template
from django.conf import settings

register = template.Library()


def _default_avatar(seed='Guest'):
    return f'https://api.dicebear.com/7.x/initials/svg?seed={quote(str(seed))}&backgroundColor=f97316'


@register.filter
def profile_image_or_default(value):
    if not value:
        return _default_avatar()

    user = getattr(value, 'user', value)
    if not getattr(user, 'is_authenticated', False):
        return _default_avatar()

    display_name = (
        getattr(user, 'get_full_name', lambda: '')()
        or getattr(user, 'username', '')
        or 'Guest'
    )

    try:
        avatar = user.avatar_url
    except (AttributeError, ValueError):
        return _default_avatar(display_name)

    if avatar:
        if settings.DEBUG and 'storage.googleapis.com' in str(avatar):
            return _default_avatar(display_name)
        return avatar

    return _default_avatar(display_name)


@register.filter
def question_image_or_none(question):
    try:
        if hasattr(question, 'image') and question.image:
            if settings.DEBUG and 'storage.googleapis.com' in str(question.image.url):
                return None
            return question.image.url
    except (ValueError, AttributeError):
        pass

    return None


@register.filter
def split(value, arg):
    if value:
        return [item.strip() for item in value.split(arg)]
    return []


@register.filter
def subtract(value, arg):
    try:
        return float(value) - float(arg)
    except (ValueError, TypeError):
        return value


@register.filter
def phone_to_whatsapp(value):
    digits = re.sub(r'\D+', '', str(value or ''))
    if not digits:
        return ''
    if digits.startswith('0') and len(digits) >= 10:
        return f"254{digits[1:]}"
    return digits
