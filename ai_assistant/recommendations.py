"""
Creator recommendation helpers shared by AI chat views and Celery tasks.

Kept separate from views so background tasks never import view modules
(enforced by sitewide.tests.test_domain_boundaries).
"""
import re

from profiles.models import CreatorProfile

VALID_SKILL_CATEGORIES = {choice.value for choice in CreatorProfile.Skill}

CATEGORY_KEYWORDS = {
    # Digital Marketplace Skills
    CreatorProfile.Skill.UI_UX: (
        'ui', 'ux', 'ui/ux', 'user interface', 'user experience', 'figma', 'wireframe',
        'wireframes', 'prototype', 'prototyping', 'design system', 'mockup', 'mockups',
        'user research', 'usability', 'product design', 'mobile design', 'app design',
    ),
    CreatorProfile.Skill.GRAPHIC_DESIGN: (
        'logo', 'branding', 'brand identity', 'graphic design', 'graphics', 'illustration',
        'illustrations', 'poster', 'flyer', 'banner', 'photoshop', 'illustrator',
        'brand guidelines', 'packaging', 'visual identity', 'vector',
    ),
    CreatorProfile.Skill.WEB_DEV: (
        'website', 'web app', 'web application', 'web development', 'frontend', 'backend',
        'fullstack', 'full stack', 'django', 'python', 'react', 'vue', 'nextjs', 'next.js',
        'node', 'nodejs', 'javascript', 'typescript', 'html', 'css', 'tailwind', 'api',
        'rest api', 'graphql', 'database', 'postgres', 'postgresql', 'mongodb', 'mysql',
        'docker', 'devops', 'tovuti', 'programu', 'flutter', 'react native', 'mobile app',
    ),
    CreatorProfile.Skill.CONTENT_WRITING: (
        'copywriting', 'copy', 'content writing', 'article', 'articles', 'blog', 'blogs',
        'blog post', 'technical writing', 'seo content', 'copywriter', 'proofreading',
        'editing', 'ghostwriting', 'press release', 'newsletter', 'makala',
    ),
    CreatorProfile.Skill.DIGITAL_MARKETING: (
        'seo', 'search engine optimization', 'digital marketing', 'social media marketing',
        'smm', 'google ads', 'facebook ads', 'instagram ads', 'marketing campaign',
        'sem', 'ppc', 'email marketing', 'growth hacking', 'content marketing', 'tangazo',
    ),
    CreatorProfile.Skill.VIDEO_ANIMATION: (
        'video editing', 'video editor', 'animation', '2d animation', '3d animation',
        'motion graphics', 'after effects', 'premiere pro', 'reels', 'tiktok video',
        'youtube video', 'explainer video', 'video production', 'picha ya video',
    ),
    CreatorProfile.Skill.AI_DATA: (
        'ai', 'artificial intelligence', 'machine learning', 'data science', 'data analysis',
        'deep learning', 'nlp', 'natural language', 'llm', 'chatbot', 'data engineering',
        'computer vision', 'predictive model', 'pandas', 'tensorflow', 'pytorch',
    ),
    CreatorProfile.Skill.AUDIO_MUSIC: (
        'audio', 'music production', 'podcast', 'voiceover', 'voice over', 'sound design',
        'audio editing', 'mastering', 'beat making', 'sauti',
    ),
    CreatorProfile.Skill.BUSINESS_CONSULTING: (
        'business plan', 'pitch deck', 'financial model', 'consulting', 'business strategy',
        'market research', 'startup advisory', 'growth strategy',
    ),
    CreatorProfile.Skill.VIRTUAL_ASSISTANCE: (
        'virtual assistant', 'data entry', 'customer support', 'admin assistant',
        'calendar management', 'email management', 'operations',
    ),
    CreatorProfile.Skill.CYBERSECURITY: (
        'cybersecurity', 'security audit', 'penetration testing', 'cloud security',
        'vulnerability assessment', 'aws', 'azure', 'gcp', 'firewall',
    ),
    CreatorProfile.Skill.COMMERCIAL: (
        'e-commerce', 'ecommerce', 'online store', 'shopify', 'woocommerce',
        'product listing', 'dropshipping', 'marketplace store',
    ),
}

RELATED_SKILL_CATEGORIES = {
    # Digital Skills Relationships
    CreatorProfile.Skill.WEB_DEV: [
        CreatorProfile.Skill.WEB_DEV,
        CreatorProfile.Skill.UI_UX,
        CreatorProfile.Skill.CYBERSECURITY,
        CreatorProfile.Skill.COMMERCIAL,
    ],
    CreatorProfile.Skill.UI_UX: [
        CreatorProfile.Skill.UI_UX,
        CreatorProfile.Skill.GRAPHIC_DESIGN,
        CreatorProfile.Skill.WEB_DEV,
    ],
    CreatorProfile.Skill.GRAPHIC_DESIGN: [
        CreatorProfile.Skill.GRAPHIC_DESIGN,
        CreatorProfile.Skill.UI_UX,
        CreatorProfile.Skill.VIDEO_ANIMATION,
    ],
    CreatorProfile.Skill.CONTENT_WRITING: [
        CreatorProfile.Skill.CONTENT_WRITING,
        CreatorProfile.Skill.DIGITAL_MARKETING,
    ],
    CreatorProfile.Skill.DIGITAL_MARKETING: [
        CreatorProfile.Skill.DIGITAL_MARKETING,
        CreatorProfile.Skill.CONTENT_WRITING,
        CreatorProfile.Skill.VIDEO_ANIMATION,
    ],
    CreatorProfile.Skill.VIDEO_ANIMATION: [
        CreatorProfile.Skill.VIDEO_ANIMATION,
        CreatorProfile.Skill.GRAPHIC_DESIGN,
        CreatorProfile.Skill.AUDIO_MUSIC,
    ],
    CreatorProfile.Skill.AI_DATA: [
        CreatorProfile.Skill.AI_DATA,
        CreatorProfile.Skill.WEB_DEV,
    ],
    CreatorProfile.Skill.AUDIO_MUSIC: [
        CreatorProfile.Skill.AUDIO_MUSIC,
        CreatorProfile.Skill.VIDEO_ANIMATION,
    ],
    CreatorProfile.Skill.BUSINESS_CONSULTING: [
        CreatorProfile.Skill.BUSINESS_CONSULTING,
        CreatorProfile.Skill.COMMERCIAL,
    ],
    CreatorProfile.Skill.VIRTUAL_ASSISTANCE: [
        CreatorProfile.Skill.VIRTUAL_ASSISTANCE,
        CreatorProfile.Skill.BUSINESS_CONSULTING,
    ],
    CreatorProfile.Skill.CYBERSECURITY: [
        CreatorProfile.Skill.CYBERSECURITY,
        CreatorProfile.Skill.WEB_DEV,
    ],
}


# Skill categories that are too generic to warrant automatic recommendations.
# If the AI returns one of these with no specific keyword match in the user's
# message, we do NOT surface creators — the user has not described a concrete need.
GENERIC_CATEGORIES = {
    'OTHER',
}


def _normalise_category(category):
    if not category:
        return None
    category = str(category).strip().upper()
    return category if category in VALID_SKILL_CATEGORIES else None


def infer_skill_category_from_text(user_message, ai_text='', category=None):
    """
    Prefer explicit user keywords over the model's broad category so concrete
    needs (e.g. "Shopify store") are not swallowed by a generic category.

    Returns None (no recommendations) when:
    - No specific skill keywords are found in the combined text, AND
    - The AI category is a generic fallback (e.g. OTHER) that does
      not indicate a concrete project need has been described.

    This prevents greetings or off-topic messages from triggering creator
    recommendations.
    """
    text = f"{user_message or ''} {ai_text or ''}".lower()
    for skill_category, keywords in CATEGORY_KEYWORDS.items():
        for keyword in keywords:
            pattern = r'(?<![a-z0-9])' + re.escape(keyword.lower()) + r'(?![a-z0-9])'
            if re.search(pattern, text):
                return skill_category.value

    # No keyword match — only use the AI category if it's specific (not generic).
    normalised = _normalise_category(category)
    if normalised and normalised not in GENERIC_CATEGORIES:
        return normalised
    return None


def _creator_image_url(creator):
    if creator.profile_image:
        return creator.profile_image.url
    if creator.user.profile_image:
        return creator.user.profile_image.url
    seed = creator.user.username or f"creator_{creator.id}"
    return f"https://api.dicebear.com/7.x/avataaars/svg?seed={seed}"


def _serialize_creator(creator, matched_category, match_type):
    return {
        'id': creator.id,
        'name': creator.user.get_full_name() or creator.user.username,
        'rating': float(creator.rating),
        'specialization': creator.get_skill_category_display(),
        'image': _creator_image_url(creator),
        'consultation_fee': float(creator.hourly_rate),
        'city': creator.get_city_display(),
        'matched_category': matched_category,
        'match_type': match_type,
    }


def build_creator_recommendations(category, limit=3):
    category = _normalise_category(category)
    if not category:
        return [], None, ''

    ordered_categories = RELATED_SKILL_CATEGORIES.get(category, [category])
    seen_categories = []
    for skill_category in ordered_categories:
        value = skill_category.value if hasattr(skill_category, 'value') else skill_category
        if value in VALID_SKILL_CATEGORIES and value not in seen_categories:
            seen_categories.append(value)

    selected = []
    seen_creators = set()
    first_match_category = None
    exact_match_found = False

    def collect_creators(verified_only):
        nonlocal first_match_category, exact_match_found
        for skill_category in seen_categories:
            filters = {'skill_category': skill_category}
            if verified_only:
                filters['is_verified'] = True
            creators = (
                CreatorProfile.objects
                .filter(**filters)
                .select_related('user')
                .order_by('-is_verified', '-rating', '-review_count', 'user__first_name')[:limit]
            )
            for creator in creators:
                if creator.id in seen_creators:
                    continue
                seen_creators.add(creator.id)
                first_match_category = first_match_category or skill_category
                if skill_category == category:
                    exact_match_found = True
                match_type = 'exact' if skill_category == category else 'related'
                selected.append(_serialize_creator(creator, skill_category, match_type))
                if len(selected) >= limit:
                    return

    collect_creators(verified_only=True)
    if len(selected) < limit:
        collect_creators(verified_only=False)

    category_label = dict(CreatorProfile.Skill.choices).get(category, 'Talent Match')
    match_label = dict(CreatorProfile.Skill.choices).get(first_match_category, category_label)

    if selected and exact_match_found:
        note = f"Showing verified creators and specialists in {category_label}."
    elif selected and first_match_category:
        note = f"No exact {category_label} creator is currently listed, so I found the closest available matches in {match_label}."
    else:
        note = f"No creators are currently listed for {category_label} or its related service areas."

    return selected, category_label, note
