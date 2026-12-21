import logging
import os
import sys

import django

# Setup Logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Add workspace root to sys.path
sys.path.append(os.getcwd())

# Setup Django Environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

from django.contrib.auth import get_user_model

from community.gamification import check_community_badges, check_experience_badges, check_reputation_badges

User = get_user_model()

def backfill_badges():
    """
    Recalculate and award badges for all existing creators.
    """
    creators = User.objects.filter(role='CREATOR')
    count = creators.count()
    
    logger.info(f"Starting badge backfill for {count} creators...")
    
    processed = 0
    for user in creators:
        try:
            # 1. Check Community (Q&A) Badges
            check_community_badges(user)
            
            # 2. Check Reputation (Recommendations) Badges
            check_reputation_badges(user)
            
            # 3. Check Experience & Verification Badges
            check_experience_badges(user)
            
            processed += 1
            if processed % 10 == 0:
                logger.info(f"Processed {processed}/{count} creators...")
                
        except Exception as e:
            logger.error(f"Error processing user {user.username}: {e}")

    logger.info(f"Backfill complete! Successfully processed {processed} creators.")

if __name__ == "__main__":
    backfill_badges()
