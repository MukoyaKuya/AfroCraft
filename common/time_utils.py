from calendar import monthrange

from django.utils import timezone


def _plural(value, unit):
    suffix = "" if value == 1 else "s"
    return f"{value} {unit}{suffix}"


def _add_months(value, months):
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(value.day, monthrange(year, month)[1])
    return value.replace(year=year, month=month, day=day)


def _whole_months_between(start, end):
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if months <= 0:
        return 0
    if _add_months(start, months) > end:
        months -= 1
    return max(months, 0)


def _append_time_parts(parts, total_seconds, max_parts=3):
    units = (
        ("week", 7 * 24 * 3600),
        ("day", 24 * 3600),
        ("hour", 3600),
        ("minute", 60),
        ("second", 1),
    )

    remaining = int(total_seconds)
    for unit, seconds_per_unit in units:
        if len(parts) >= max_parts:
            break
        value = remaining // seconds_per_unit
        if value:
            parts.append(_plural(value, unit))
            remaining %= seconds_per_unit
    return parts


def _format_delta(start, end):
    total_seconds = int((end - start).total_seconds())

    if total_seconds < 5:
        return "just now"
    if total_seconds < 60:
        return _plural(total_seconds, "second")
    if total_seconds < 3600:
        minutes = total_seconds // 60
        seconds = total_seconds % 60
        parts = [_plural(minutes, "minute")]
        if minutes < 5 and seconds:
            parts.append(_plural(seconds, "second"))
        return ", ".join(parts)
    if total_seconds < 86400:
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        parts = [_plural(hours, "hour")]
        if hours < 6 and minutes:
            parts.append(_plural(minutes, "minute"))
        return ", ".join(parts)

    months = _whole_months_between(start, end)
    if months:
        anchor = _add_months(start, months)
        years, remaining_months = divmod(months, 12)
        parts = []
        if years:
            parts.append(_plural(years, "year"))
        if remaining_months:
            parts.append(_plural(remaining_months, "month"))

        _append_time_parts(parts, (end - anchor).total_seconds())
        return ", ".join(parts[:3])

    parts = []
    _append_time_parts(parts, total_seconds)
    return ", ".join(parts[:3])


def precise_relative_time(value, now=None):
    if not value:
        return ""

    current = now or timezone.now()
    if timezone.is_naive(value):
        value = timezone.make_aware(value, timezone.get_current_timezone())
    if timezone.is_naive(current):
        current = timezone.make_aware(current, timezone.get_current_timezone())

    value = timezone.localtime(value)
    current = timezone.localtime(current)

    if value > current:
        future_delta = _format_delta(current, value)
        return "just now" if future_delta == "just now" else f"in {future_delta}"
    return f"{_format_delta(value, current)} ago"
