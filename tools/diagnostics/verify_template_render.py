import os

import django
from django.template.loader import get_template

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

try:
    print("Loading feed.html...")
    t = get_template('skillhub/feed.html')
    print("Template loaded successfully.")
    
    # Render with dummy context
    ctx = {
        'user': type('User', (), {'username': 'TestUser', 'is_authenticated': True, 'profile_image': None})(),
        'questions': [],
        'has_more': False,
    }
    
    # We can't easily robustly render the whole thing without full context processors, 
    # but we can try to inspect the node list or render a substring.
    # Let's just try to render it and catch errors.
    from django.http import HttpRequest
    request = HttpRequest()
    request.user = ctx['user']
    
    print("Attempting render...")
    content = t.render(ctx, request)
    print("Render complete!")
    
    # Check for raw tags in output
    if '{{' in content and '}}' in content:
        print("\n!!! WARNING: POTENTIAL RAW TAGS FOUND IN OUTPUT !!!")
        # Find where
        start = content.find('{{')
        print(f"Context around match: ...{content[start-50:start+50]}...")
    else:
        print("No raw tags '{{' found in output.")

except Exception as e:
    print(f"\nError: {e}")
