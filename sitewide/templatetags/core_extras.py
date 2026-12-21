import json
import re
from datetime import timedelta

from django import template
from django.contrib import admin
from django.contrib.admin.models import LogEntry
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.html import strip_tags
from django.utils.text import Truncator

from community.models import Question
from profiles.models import CreatorProfile
from security.models import UserReport
from users.models import User

register = template.Library()


@register.filter
def multiply(value, arg):
    try:
        return float(value) * float(arg)
    except (ValueError, TypeError):
        return 0


@register.filter
def html_excerpt(value, words=24):
    if not value:
        return ''

    text = str(value)
    without_headings = re.sub(r'<h[1-6][^>]*>.*?</h[1-6]>', ' ', text, flags=re.IGNORECASE | re.DOTALL)
    with_breaks = re.sub(
        r'(</(?:p|div|li|blockquote|section|article)>|<br\s*/?>)',
        ' ',
        without_headings,
        flags=re.IGNORECASE,
    )
    plain_text = re.sub(r'\s+', ' ', strip_tags(with_breaks)).strip()

    if not plain_text:
        plain_text = re.sub(r'\s+', ' ', strip_tags(text)).strip()

    plain_text = re.sub(
        r'^[A-Z0-9][A-Z0-9\s&,.:\'’/-]{8,90}\s+(?=[A-Z][a-z])',
        '',
        plain_text,
    ).strip()

    return Truncator(plain_text).words(int(words), truncate='...')


@register.simple_tag
def get_admin_dashboard_stats():
    now = timezone.now()
    month_ago = now - timedelta(days=29)

    total_users = User.objects.count()
    new_users_30d = User.objects.filter(date_joined__gte=month_ago).count()
    total_creators = CreatorProfile.objects.filter(is_verified=True).count()
    pending_creators = CreatorProfile.objects.filter(is_verified=False).count()
    total_questions = Question.objects.count()
    unanswered_questions = Question.objects.filter(answers__isnull=True).count()
    pending_violation_reports = UserReport.objects.filter(status=UserReport.Status.PENDING).count()

    reg_data = User.objects.filter(date_joined__gte=month_ago) \
        .annotate(date=TruncDate('date_joined')) \
        .values('date') \
        .annotate(count=Count('id')) \
        .order_by('date')
    reg_dict = {item['date']: item['count'] for item in reg_data}

    labels = []
    counts = []
    for index in range(30):
        day = (month_ago + timedelta(days=index)).date()
        labels.append(day.strftime('%b %d'))
        counts.append(reg_dict.get(day, 0))

    role_dist = User.objects.values('role').annotate(count=Count('id'))
    role_labels = []
    role_data = []
    role_map = dict(User.Role.choices)
    for item in role_dist:
        role_labels.append(role_map.get(item['role'], item['role']))
        role_data.append(item['count'])

    recent_users = User.objects.order_by('-date_joined')[:5]
    recent_actions = LogEntry.objects.select_related('content_type', 'user').order_by('-action_time')[:8]

    return {
        'total_users': total_users,
        'new_users_30d': new_users_30d,
        'total_creators': total_creators,
        'pending_creators': pending_creators,
        'total_questions': total_questions,
        'unanswered_questions': unanswered_questions,
        'pending_violation_reports': pending_violation_reports,
        'chart_labels': json.dumps(labels),
        'chart_data': json.dumps(counts),
        'role_labels': json.dumps(role_labels),
        'role_data': json.dumps(role_data),
        'recent_users': recent_users,
        'recent_actions': recent_actions,
        'today_date': now.strftime('%d %b, %Y'),
    }


@register.simple_tag(takes_context=True)
def get_admin_app_list(context):
    request = context.get('request')
    if not request:
        return []
    app_list = admin.site.get_app_list(request)
    for app in app_list:
        for model in app.get('models', []):
            if model.get('object_name') == 'UserReport':
                model['name'] = 'Violation Reports'
    return app_list


COUNTY_GRADIENTS = {
    'NAIROBI': 'bg-gradient-to-r from-[#7BA3C9] to-[#B8D4E8]',
    'MOMBASA': 'bg-gradient-to-r from-[#6BBFC3] to-[#B2E3E5]',
    'KISUMU': 'bg-gradient-to-r from-[#8DB580] to-[#C4E5B8]',
    'NAKURU': 'bg-gradient-to-r from-[#9B8DB5] to-[#D4CCE5]',
    'UASIN_GISHU': 'bg-gradient-to-r from-[#E5A86F] to-[#F5D5B8]',
    'KILIFI': 'bg-gradient-to-r from-[#F5A3B3] to-[#FCD5CE]',
    'KWALE': 'bg-gradient-to-r from-[#A0B4B7] to-[#DCE6F1]',
    'TAITA_TAVETA': 'bg-gradient-to-r from-[#fbbf24] to-[#fef3c7]',
    'LAMU': 'bg-gradient-to-r from-[#22d3ee] to-[#cffafe]',
    'TANA_RIVER': 'bg-gradient-to-r from-[#38bdf8] to-[#e0f2fe]',
    'KIAMBU': 'bg-gradient-to-r from-[#60a5fa] to-[#dbeafe]',
    'MURANGA': 'bg-gradient-to-r from-[#818cf8] to-[#e0e7ff]',
    'NYERI': 'bg-gradient-to-r from-[#a78bfa] to-[#f3e8ff]',
    'KIRINYAGA': 'bg-gradient-to-r from-[#c084fc] to-[#f3e8ff]',
    'NYANDARUA': 'bg-gradient-to-r from-[#f472b6] to-[#fce7f3]',
    'MACHAKOS': 'bg-gradient-to-r from-[#fb7185] to-[#ffe4e6]',
    'MAKUENI': 'bg-gradient-to-r from-[#f87171] to-[#fee2e2]',
    'KITUI': 'bg-gradient-to-r from-[#fb923c] to-[#ffedd5]',
    'EMBU': 'bg-gradient-to-r from-[#facc15] to-[#fef9c3]',
    'THARAKA_NITHI': 'bg-gradient-to-r from-[#a3e635] to-[#ecfccb]',
    'MERU': 'bg-gradient-to-r from-[#4ade80] to-[#dcfce7]',
    'ISIOLO': 'bg-gradient-to-r from-[#34d399] to-[#d1fae5]',
    'MARSABIT': 'bg-gradient-to-r from-[#2dd4bf] to-[#ccfbf1]',
    'KAKAMEGA': 'bg-gradient-to-r from-[#22d3ee] to-[#ecfeff]',
    'BUNGOMA': 'bg-gradient-to-r from-[#38bdf8] to-[#f0f9ff]',
    'BUSIA': 'bg-gradient-to-r from-[#60a5fa] to-[#eff6ff]',
    'VIHIGA': 'bg-gradient-to-r from-[#818cf8] to-[#eef2ff]',
    'SIAYA': 'bg-gradient-to-r from-[#a78bfa] to-[#f5f3ff]',
    'HOMA_BAY': 'bg-gradient-to-r from-[#c084fc] to-[#faf5ff]',
    'MIGORI': 'bg-gradient-to-r from-[#f472b6] to-[#fdf2f8]',
    'KISII': 'bg-gradient-to-r from-[#fb7185] to-[#fff1f2]',
    'NYAMIRA': 'bg-gradient-to-r from-[#f87171] to-[#fef2f2]',
    'KERICHO': 'bg-gradient-to-r from-[#fb923c] to-[#fff7ed]',
    'BOMET': 'bg-gradient-to-r from-[#facc15] to-[#fefcbf]',
    'NAROK': 'bg-gradient-to-r from-[#a3e635] to-[#f7fee7]',
    'KAJIADO': 'bg-gradient-to-r from-[#4ade80] to-[#f0fdf4]',
    'NANDI': 'bg-gradient-to-r from-[#34d399] to-[#ecfdf5]',
    'BARINGO': 'bg-gradient-to-r from-[#2dd4bf] to-[#f0fdfa]',
    'LAIKIPIA': 'bg-gradient-to-r from-[#94a3b8] to-[#f1f5f9]',
    'SAMBURU': 'bg-gradient-to-r from-[#a1a1aa] to-[#f4f4f5]',
    'ELGEYO_MARAKWET': 'bg-gradient-to-r from-[#a8a29e] to-[#f5f5f4]',
    'TRANS_NZOIA': 'bg-gradient-to-r from-[#f43f5e] to-[#ffe4e6]',
    'WEST_POKOT': 'bg-gradient-to-r from-[#ea580c] to-[#ffedd5]',
    'TURKANA': 'bg-gradient-to-r from-[#d97706] to-[#fef3c7]',
    'GARISSA': 'bg-gradient-to-r from-[#ca8a04] to-[#fef9c3]',
    'WAJIR': 'bg-gradient-to-r from-[#65a30d] to-[#d9f99d]',
    'MANDERA': 'bg-gradient-to-r from-[#059669] to-[#a7f3d0]',
}


@register.filter
def county_gradient(county_code):
    if not county_code:
        return 'bg-gradient-to-r from-[#A0B4B7] to-[#DCE6F1]'
    return COUNTY_GRADIENTS.get(str(county_code).upper(), 'bg-gradient-to-r from-[#A0B4B7] to-[#DCE6F1]')


@register.filter
def county_gradient_style(county_code):
    gradient_class = county_gradient(county_code)
    colors = re.findall(r'#(?:[0-9a-fA-F]{3}){1,2}', gradient_class)
    if len(colors) >= 2:
        return f"background: linear-gradient(90deg, {colors[0]} 0%, {colors[1]} 100%);"
    return "background: linear-gradient(90deg, #A0B4B7 0%, #DCE6F1 100%);"
