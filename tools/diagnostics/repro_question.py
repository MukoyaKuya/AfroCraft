
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
django.setup()

from community.models import Question
from profiles.models import CreatorProfile
from users.models import User


def create_question():
    try:
        # Get or create a test user
        user, created = User.objects.get_or_create(username='test_user_repro', defaults={'email': 'test@example.com'})
        
        print("Creating question without image...")
        q = Question.objects.create(
            author=user,
            title="Test Question",
            content="This is a test content",
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN
        )
        print(f"Success! Question created: {q.pk}")
        
    except Exception as e:
        print(f"Caught exception: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    create_question()
