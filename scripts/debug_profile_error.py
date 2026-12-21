import os
import sys

import django

# Add workspace root to sys.path
sys.path.append(os.getcwd())

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.test import RequestFactory

from profiles.models import CreatorProfile
from profiles.views import creator_detail_view

User = get_user_model()
factory = RequestFactory()

profiles = CreatorProfile.objects.all()
print(f"Checking {profiles.count()} profiles...")

for profile in profiles:
    try:
        request = factory.get(f'/creators/{profile.pk}/')
        # Create a mock user
        request.user = User.objects.first() # Use any user
        # Add messages middleware mock
        request._messages = messages.storage.default_storage(request)
        
        creator_detail_view(request, pk=profile.pk)
    except Exception as e:
        print(f"Error for profile PK {profile.pk} ({profile.user.username if profile.user else 'No User'}): {e}")
        import traceback
        traceback.print_exc()
