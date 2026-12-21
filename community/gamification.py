import logging

from community.models import Answer
from users.models import Badge, UserBadge

logger = logging.getLogger(__name__)

def check_community_badges(user):
    """
    Check for Q&A badges.
    """
    answers_count = Answer.objects.filter(author=user).count()
    accepted_count = Answer.objects.filter(author=user, is_accepted=True).count()

    if answers_count >= 1:
        ensure_badge(user, 'helper', 'Community Helper', 'Posted your first answer', 'volunteer_activism', 'blue')
    if answers_count >= 10:
        ensure_badge(user, 'scholar', 'Community Mentor', 'Provided 10 public answers', 'psychology', 'purple')
    if answers_count >= 50:
        ensure_badge(user, 'luminary', 'Community Luminary', 'Provided 50 public answers', 'auto_awesome', 'cyan')
    
    if accepted_count >= 5:
        ensure_badge(user, 'top-contributor', 'Top Contributor', '5 accepted answers', 'workspace_premium', 'emerald')

def check_reputation_badges(user):
    """
    Check for recommendation milestones.
    """
    if not hasattr(user, 'creator_profile'):
        return

    review_count = user.creator_profile.review_count
    
    if review_count >= 10:
        ensure_badge(user, 'rising-star', 'Rising Star', 'Received 10 recommendations', 'star', 'gold')
    if review_count >= 100:
        ensure_badge(user, 'clients-choice', "Client's Choice", 'Received 100 recommendations', 'favorite', 'rose')
    if review_count >= 1000:
        ensure_badge(user, 'creative-titan', 'Creative Titan', 'Received 1000 recommendations', 'diamond', 'indigo')

def check_experience_badges(user):
    """
    Check for professional experience and verification markers.
    """
    if not hasattr(user, 'creator_profile'):
        return

    profile = user.creator_profile
    
    if profile.years_of_experience >= 10:
        ensure_badge(user, 'decade-excellence', 'Decade of Excellence', '10+ years of professional experience', 'military_tech', 'silver')
    if profile.years_of_experience >= 25:
        ensure_badge(user, 'veteran-creator', 'Veteran Creator', '25+ years of professional experience', 'verified', 'gold')

def ensure_badge(user, slug, name, description, icon_name='military_tech', color='blue'):
    """
    Award badge if not exists. Also creates Badge definition if missing (Auto-seeding).
    """
    try:
        badge, created = Badge.objects.get_or_create(
            slug=slug,
            defaults={
                'name': name,
                'description': description,
                'icon_name': icon_name,
                'color': color
            }
        )

        # If it already existed but needs a color update (optional)
        if not created and badge.color != color:
             badge.color = color
             badge.save()

        if not UserBadge.objects.filter(user=user, badge=badge).exists():
            UserBadge.objects.create(user=user, badge=badge)
            logger.info(f"Awarded badge {slug} to {user.username}")
            return True

    except Exception as e:
        logger.error(f"Error checking badge {slug}: {e}")

    return False
