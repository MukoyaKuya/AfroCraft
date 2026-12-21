"""
Spam detection utilities for content analysis and spam scoring.
"""
import hashlib
import re
from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone

SPAM_KEYWORDS = [
    'buy now', 'click here', 'limited time', 'act now', 'hurry up',
    'make money fast', 'work from home', 'free money', 'get rich quick',
    'million dollars', 'nigerian prince', 'inheritance', 'lottery winner',
    'bitcoin investment', 'crypto profit', 'guaranteed returns',
    'viagra', 'cialis', 'weight loss', 'diet pills',
    'casino', 'poker', 'betting', 'slots',
    'congratulations', 'winner', 'claim your prize',
    'no credit check', 'guaranteed approval',
    'MLM', 'multi level marketing', 'pyramid scheme',
]

SPAM_URL_PATTERNS = [
    r'bit\.ly',
    r'tinyurl',
    r'goo\.gl',
    r't\.co',
    r'ow\.ly',
]

DISPOSABLE_EMAIL_DOMAINS = {
    'tempmail.com', 'guerrillamail.com', '10minutemail.com',
    'throwaway.email', 'mailinator.com', 'temp-mail.org',
    'fakeinbox.com', 'trashmail.com', 'getnada.com',
}


def calculate_spam_score(text, check_links=True):
    """
    Calculate spam score for given text from 0 to 100.
    """
    if not text:
        return 0

    text_lower = text.lower()
    score = 0

    keyword_matches = sum(1 for keyword in SPAM_KEYWORDS if keyword in text_lower)
    score += min(keyword_matches * 15, 50)

    caps_ratio = sum(1 for c in text if c.isupper()) / max(len(text), 1)
    if caps_ratio > 0.5:
        score += 20
    elif caps_ratio > 0.3:
        score += 10

    if check_links:
        url_count = len(re.findall(r'https?://[^\s]+', text))
        if url_count >= 5:
            score += 30
        elif url_count >= 3:
            score += 15

        for pattern in SPAM_URL_PATTERNS:
            if re.search(pattern, text_lower):
                score += 20
                break

    special_chars = sum(1 for c in text if not c.isalnum() and not c.isspace())
    special_ratio = special_chars / max(len(text), 1)
    if special_ratio > 0.3:
        score += 15

    if re.search(r'(.)\1{4,}', text):
        score += 10

    exclamation_count = text.count('!')
    if exclamation_count >= 5:
        score += 15
    elif exclamation_count >= 3:
        score += 5

    return min(score, 100)


def is_spam(text, threshold=60):
    """
    Determine if text is spam based on threshold.
    """
    return calculate_spam_score(text) >= threshold


def is_disposable_email(email):
    """
    Check if email uses a disposable/temporary email service.
    """
    try:
        domain = email.split('@')[1].lower()

        if domain in DISPOSABLE_EMAIL_DOMAINS:
            return True

        try:
            from disposable_email_domains import blocklist
            return domain in blocklist
        except ImportError:
            pass

        return False
    except (IndexError, AttributeError):
        return False


def generate_content_hash(content):
    """
    Generate SHA-256 hash of content for duplicate detection.
    """
    normalized = ' '.join(content.lower().split())
    return hashlib.sha256(normalized.encode('utf-8')).hexdigest()


def is_duplicate_content(content, user_id=None, time_window_hours=24):
    """
    Check if content is a duplicate of recent submissions.
    """
    from security.models import ContentHash

    content_hash = generate_content_hash(content)
    cutoff_time = timezone.now() - timedelta(hours=time_window_hours)

    query = ContentHash.objects.filter(
        content_hash=content_hash,
        created_at__gte=cutoff_time
    )

    if user_id:
        query = query.filter(user_id=user_id)

    return query.exists()


def save_content_hash(content, user_id=None):
    """
    Save content hash for duplicate detection.
    """
    from security.models import ContentHash

    content_hash = generate_content_hash(content)
    ContentHash.objects.create(
        content_hash=content_hash,
        user_id=user_id
    )


def check_user_post_frequency(user_id, limit=10, time_window_minutes=10):
    """
    Check if user is posting too frequently.
    """
    cache_key = f'post_count:{user_id}'
    count = cache.get(cache_key, 0)

    if count >= limit:
        return True

    cache.set(cache_key, count + 1, timeout=time_window_minutes * 60)
    return False


def is_suspicious_username(username):
    """
    Check if username matches common bot patterns.
    """
    patterns = [
        r'^user\d{6,}$',
        r'^test\d+$',
        r'^[a-z]+\d{8,}$',
        r'^\d{8,}$',
    ]

    username_lower = username.lower()
    return any(re.match(pattern, username_lower) for pattern in patterns)


def calculate_user_trust_score(user):
    """
    Calculate trust score for a user from 0 to 100.
    """
    score = 0

    if user.is_email_verified:
        score += 25

    account_age_days = (timezone.now() - user.date_joined).days
    if account_age_days >= 30:
        score += 30
    elif account_age_days >= 7:
        score += 20
    elif account_age_days >= 1:
        score += 10

    if hasattr(user, 'creator_profile'):
        if user.creator_profile.bio:
            score += 10
        if user.creator_profile.profile_image:
            score += 5

    activity_count = (
        user.questions_asked.count() +
        user.answers_given.count() +
        user.appointments_booked.count()
    )

    if activity_count >= 50:
        score += 20
    elif activity_count >= 10:
        score += 15
    elif activity_count >= 1:
        score += 10

    if hasattr(user, 'reputation') and user.reputation >= 1000:
        score += 10

    return min(score, 100)


def get_user_trust_level(user):
    """
    Get user trust level from 0 to 3.
    """
    score = calculate_user_trust_score(user)

    if score >= 80:
        return 3
    if score >= 50:
        return 2
    if score >= 25:
        return 1
    return 0


def check_content_similarity(text1, text2, threshold=0.8):
    """
    Check similarity between two texts using Levenshtein distance when available.
    """
    try:
        import Levenshtein

        norm1 = ' '.join(text1.lower().split())
        norm2 = ' '.join(text2.lower().split())

        similarity = Levenshtein.ratio(norm1, norm2)

        return similarity >= threshold
    except ImportError:
        return text1.lower().strip() == text2.lower().strip()


__all__ = [
    'calculate_spam_score',
    'is_spam',
    'is_disposable_email',
    'generate_content_hash',
    'is_duplicate_content',
    'save_content_hash',
    'check_user_post_frequency',
    'is_suspicious_username',
    'calculate_user_trust_score',
    'get_user_trust_level',
    'check_content_similarity',
]
