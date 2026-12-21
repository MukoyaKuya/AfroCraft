import re

from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


class ComplexityPasswordValidator:
    """
    Validate that password meets complexity requirements:
    - At least one uppercase letter
    - At least one lowercase letter
    - At least one digit
    - At least one special character
    """

    def validate(self, password, user=None):
        errors = []

        if not re.search(r'[A-Z]', password):
            errors.append(_("Password must contain at least one uppercase letter (A-Z)."))

        if not re.search(r'[a-z]', password):
            errors.append(_("Password must contain at least one lowercase letter (a-z)."))

        if not re.search(r'[0-9]', password):
            errors.append(_("Password must contain at least one number (0-9)."))

        if not re.search(r'[!@#$%^&*(),.?":{}|<>_\-+=\[\]\\\/~`]', password):
            errors.append(_("Password must contain at least one special character (!@#$%^&*, etc.)."))

        if errors:
            raise ValidationError(errors)

    def get_help_text(self):
        return _(
            "Your password must contain at least one uppercase letter, "
            "one lowercase letter, one number, and one special character."
        )


class CommonPatternValidator:
    """Validate that password does not contain common weak patterns."""

    COMMON_PATTERNS = [
        r'12345', r'password', r'admin', r'letmein', r'welcome',
        r'qwerty', r'abc123', r'monkey', r'master', r'login',
    ]

    def validate(self, password, user=None):
        password_lower = password.lower()

        for pattern in self.COMMON_PATTERNS:
            if pattern in password_lower:
                raise ValidationError(
                    _("Password contains a common pattern '%(pattern)s' that is easily guessed."),
                    code='common_pattern',
                    params={'pattern': pattern},
                )

        if re.search(r'(.)\1{3,}', password):
            raise ValidationError(
                _("Password contains too many repeating characters."),
                code='repeating_chars',
            )

    def get_help_text(self):
        return _("Your password must not contain common patterns or repeating characters.")
