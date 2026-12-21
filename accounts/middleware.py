class EmailVerificationMiddleware:
    """
    Require verified email for authenticated write actions.
    """

    WRITE_METHODS = {'POST', 'PUT', 'PATCH', 'DELETE'}

    EXEMPT_PATHS = [
        '/verify-email/',
        '/resend-verification/',
        '/logout/',
        '/static/',
        '/media/',
        '/admin/',
        '/accounts/logout/',
    ]

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            from django.conf import settings

            if settings.DEBUG or getattr(settings, "TESTING", False) or request.user.is_staff:
                return self.get_response(request)

            is_exempt = any(request.path.startswith(path) for path in self.EXEMPT_PATHS)
            if (
                not is_exempt
                and request.method in self.WRITE_METHODS
                and not request.user.is_email_verified
            ):
                from django.contrib import messages
                from django.shortcuts import redirect

                messages.warning(
                    request,
                    "Please verify your email address before performing this action."
                )
                return redirect('resend_verification')

        return self.get_response(request)
