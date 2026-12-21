"""
Seed test data for Locust load testing.

Creates 55 users with predictable usernames (load_client_001 - load_client_055)
and password 'LoadTest123!', plus community Questions and Answers, and Messages
so Locust users can discover and interact with content.

Usage:
    DJANGO_SETTINGS_MODULE=config.settings.test python3 manage.py shell < scripts/seed_loadtest_data.py
"""
import os
import random

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")

import django

django.setup()

from django.contrib.auth import get_user_model

from community.models import Answer, Question
from messaging.models import Message

User = get_user_model()

CLIENT_COUNT = 55
PASSWORD = "LoadTest123!"

# ── Create load-test users ──────────────────────────────────────────────
print(f"Creating {CLIENT_COUNT} load-test users ...")
created = 0
for i in range(1, CLIENT_COUNT + 1):
    username = f"load_client_{i:03d}"
    email = f"{username}@loadtest.local"
    user, was_created = User.objects.get_or_create(
        username=username,
        defaults={
            "email": email,
            "role": "CLIENT",
            "is_email_verified": True,
            "is_active": True,
        },
    )
    if was_created:
        user.set_password(PASSWORD)
        user.save()
        created += 1

print(f"  Created: {created}, Already existed: {CLIENT_COUNT - created}")

# Ensure we have at least one creator user for variety
creator = User.objects.filter(role="CREATOR").first()
if not creator:
    creator = User.objects.create_user(
        username="load_creator",
        email="load_creator@loadtest.local",
        password=PASSWORD,
        role="CREATOR",
        is_email_verified=True,
        is_active=True,
    )
    print("  Created creator user: load_creator")
else:
    creator.set_password(PASSWORD)
    creator.save()
    print(f"  Using existing creator: {creator.username}")

users = list(User.objects.filter(username__startswith="load_client_"))
creator_user = User.objects.get(username="load_creator")

# ── Create Questions ────────────────────────────────────────────────────
print("\nCreating Questions ...")

question_data = [
    {
        "title": "How should I scope a website redesign?",
        "content": "We are a small Nairobi bakery and want a new website with online ordering. What should the brief include?",
        "skill_category": "WEB_DEV",
    },
    {
        "title": "Logo plus full brand identity -- what's a fair budget?",
        "content": "I'm launching a skincare line and need a logo, colour palette and packaging. What should I expect to pay?",
        "skill_category": "GRAPHIC_DESIGN",
    },
    {
        "title": "Figma prototype before development?",
        "content": "Is it worth paying for a clickable Figma prototype before hiring a developer for our mobile app?",
        "skill_category": "UI_UX",
    },
    {
        "title": "Short-form video editing for TikTok and Reels",
        "content": "How many edited clips per month is realistic for one editor, and how should I structure the retainer?",
        "skill_category": "VIDEO_ANIMATION",
    },
    {
        "title": "Shopify vs WooCommerce for a Kenyan store",
        "content": "Which platform works better with M-Pesa payments for a store selling about 200 products?",
        "skill_category": "COMMERCIAL",
    },
    {
        "title": "SEO content plan for a new blog",
        "content": "How many articles per month should a copywriter produce to start ranking for local searches?",
        "skill_category": "CONTENT_WRITING",
    },
    {
        "title": "Mixing and mastering an EP",
        "content": "I have 5 tracks recorded. What files should I send a mixing engineer and what turnaround is normal?",
        "skill_category": "AUDIO_MUSIC",
    },
    {
        "title": "Automating customer support with AI",
        "content": "Can a data/AI freelancer build a WhatsApp bot that answers common customer questions for our shop?",
        "skill_category": "AI_DATA",
    },
]

q_created = 0
question_objects = []
for i, qd in enumerate(question_data):
    author = users[i % len(users)] if users else creator_user
    q, was_created = Question.objects.get_or_create(
        title=qd["title"],
        defaults={
            "content": qd["content"],
            "author": author,
            "skill_category": qd.get("skill_category"),
        },
    )
    if was_created:
        q_created += 1
    question_objects.append(q)

print(f"  Questions created: {q_created}/{len(question_data)}")

# ── Create Answers on questions ─────────────────────────────────────────
print("  Creating Answers ...")
a_created = 0
for q in question_objects:
    for j in range(random.randint(1, 3)):
        answer_author = random.choice(users + [creator_user])
        content = f"This is test answer #{j+1} to: {q.title[:40]}. Here is some helpful project advice."
        Answer.objects.create(
            question=q,
            author=answer_author,
            content=content,
        )
        a_created += 1

print(f"  Answers created: {a_created}")

# ── Create Messages between users ───────────────────────────────────────
print("\nCreating Messages ...")
m_created = 0
for i in range(0, min(len(users), 30), 2):
    sender = users[i]
    recipient = users[i + 1] if i + 1 < len(users) else creator_user
    for msg_text in [
        f"Hello from {sender.username}!",
        "Re: Let's discuss your project brief.",
        "Are you available for a call?",
    ]:
        Message.objects.create(
            sender=sender,
            recipient=recipient,
            content=msg_text,
        )
        m_created += 1

print(f"  Messages created: {m_created}")

print("\n=== Seed complete ===")
print(f"Total load users: {User.objects.filter(username__startswith='load_').count()}")
print(f"Total questions: {Question.objects.count()}")
print(f"Total answers: {Answer.objects.count()}")
print(f"Total messages: {Message.objects.count()}")
