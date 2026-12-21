from django import template

from common.time_utils import precise_relative_time

register = template.Library()


@register.filter(name="precise_relative_time")
def precise_relative_time_filter(value):
    return precise_relative_time(value)
