import re

from django import template
from django.urls import reverse
from django.utils.safestring import mark_safe

from common.html_sanitizer import sanitize_rich_html

register = template.Library()


@register.filter(name="sanitized_html")
def sanitized_html(value):
    """Bleach-clean rich HTML, then mark safe for template rendering."""
    return mark_safe(sanitize_rich_html(value))


CHECKLIST_MARKER_PATTERN = re.compile(r'(?<!^)(?=\s*(?:✅|☑|✓|✔)\s+)')


def _link_mentions_and_hashtags(value):
    if not value:
        return ""

    from django.utils.html import escape

    value = escape(value)
    mention_pattern = r'(?P<prefix>\s|^)@(?P<username>[\w\.\-]+)'

    def replace_mention(match):
        prefix = match.group('prefix')
        username = match.group('username')
        url = reverse('public_profile', args=[username])
        return f'{prefix}<a href="{url}" class="text-blue-600 hover:underline font-medium hover-card-trigger" data-username="{username}">@{username}</a>'

    value = re.sub(mention_pattern, replace_mention, value)
    hashtag_pattern = r'(?P<prefix>\s|^)#(?P<tag>\w+)'

    def replace_hashtag(match):
        prefix = match.group('prefix')
        tag = match.group('tag')
        url = f"/skill-hub/?q=%23{tag}"
        return f'{prefix}<a href="{url}" class="text-blue-600 hover:underline">#{tag}</a>'

    return re.sub(hashtag_pattern, replace_hashtag, value)


def _render_paragraph(paragraph):
    paragraph = paragraph.strip()
    if not paragraph:
        return ""

    lines = [line.strip() for line in paragraph.split('\n') if line.strip()]
    checklist_lines = []
    intro_lines = []

    for line in lines:
        parts = [part.strip() for part in CHECKLIST_MARKER_PATTERN.split(line) if part.strip()]
        for part in parts:
            if re.match(r'^(?:✅|☑|✓|✔)\s+', part):
                checklist_lines.append(part)
            else:
                intro_lines.append(part)

    if checklist_lines:
        intro = '<br>'.join(intro_lines)
        items = ''.join(f'<li>{item}</li>' for item in checklist_lines)
        intro_html = f'<p>{intro}</p>' if intro else ''
        return f'{intro_html}<ul class="rich-checklist">{items}</ul>'

    return f"<p>{'<br>'.join(lines)}</p>"


@register.filter(name='process_mentions')
def process_mentions(value):
    value = _link_mentions_and_hashtags(value)
    return mark_safe(value)


@register.filter(name='rich_linebreaks')
def rich_linebreaks(value):
    value = _link_mentions_and_hashtags(value)
    value = value.replace('\r\n', '\n').replace('\r', '\n')
    paragraphs = re.split(r'\n{2,}', value.strip())
    rendered = []
    for paragraph in paragraphs:
        line_broken = _render_paragraph(paragraph)
        if line_broken:
            rendered.append(line_broken)
    return mark_safe('\n'.join(rendered))
