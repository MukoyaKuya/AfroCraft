"""Sanitize untrusted rich HTML before safe template rendering."""

from __future__ import annotations

import re

import bleach

# CKEditor / article allowlist — formatting only, no scripts/event handlers.
ALLOWED_TAGS = frozenset(
    {
        "a",
        "abbr",
        "b",
        "blockquote",
        "br",
        "caption",
        "code",
        "col",
        "colgroup",
        "div",
        "em",
        "figcaption",
        "figure",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "hr",
        "i",
        "img",
        "li",
        "ol",
        "p",
        "pre",
        "span",
        "strong",
        "sub",
        "sup",
        "table",
        "tbody",
        "td",
        "tfoot",
        "th",
        "thead",
        "tr",
        "u",
        "ul",
    }
)

ALLOWED_ATTRIBUTES = {
    "a": ["href", "title", "rel", "target"],
    "abbr": ["title"],
    "img": ["src", "alt", "title", "width", "height"],
    "td": ["colspan", "rowspan"],
    "th": ["colspan", "rowspan"],
    "col": ["span"],
    "colgroup": ["span"],
    "*": ["class"],
}

ALLOWED_PROTOCOLS = frozenset({"http", "https", "mailto"})

_DANGEROUS_BLOCK_RE = re.compile(
    r"<(script|style|iframe|object|embed)\b[^>]*>.*?</\1\s*>",
    flags=re.IGNORECASE | re.DOTALL,
)


def sanitize_rich_html(value: str | None) -> str:
    """
    Return bleach-cleaned HTML safe for mark_safe / |safe rendering.

    Strips ``<script>`` (including contents), event handlers, and
    ``javascript:`` URLs while preserving common CKEditor formatting tags.
    """
    if not value:
        return ""
    pre_cleaned = _DANGEROUS_BLOCK_RE.sub("", value)
    return bleach.clean(
        pre_cleaned,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=ALLOWED_PROTOCOLS,
        strip=True,
    )
