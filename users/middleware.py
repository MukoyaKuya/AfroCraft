from django.utils import timezone


class LastActivityMiddleware:
    """
    Updates the last_activity timestamp for authenticated users.

    Uses session-based debouncing to avoid writing on every request.
    """

    DEBOUNCE_SECONDS = 60

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        if request.user.is_authenticated:
            self._mark_presence_seen(request.user.pk)
            self._update_activity_if_needed(request)

        return response

    def _update_activity_if_needed(self, request):
        from users.models import User

        last_update = request.session.get('_last_activity_update', 0)
        now = timezone.now()
        now_timestamp = now.timestamp()

        if now_timestamp - last_update > self.DEBOUNCE_SECONDS:
            User.objects.filter(pk=request.user.pk).update(last_activity=now)
            request.session['_last_activity_update'] = now_timestamp

    def _mark_presence_seen(self, user_id):
        from community.realtime import mark_user_seen

        mark_user_seen(user_id)
