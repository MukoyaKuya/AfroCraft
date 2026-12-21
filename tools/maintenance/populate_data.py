
import os
import random
import sys
from datetime import timedelta

import django
from django.utils import timezone

# Set path to project root
sys.path.append(r'c:\Users\Little Human\Desktop\Ujuzi.Space')
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
django.setup()

from jobs.models import Job
from profiles.models import County, CreatorProfile
from users.models import User


def populate():
    print("Starting data population...")

    # Data Source
    first_names = ["James", "Sarah", "David", "Mary", "Michael", "Jennifer", "John", "Elizabeth", "Robert", "Linda"]
    last_names = ["Mwangi", "Kamau", "Ochieng", "Kiprop", "Mutua", "Njoroge", "Odhiambo", "Wanjiku", "Otieno", "Kimani"]
    skill_categories = ['FAMILY', 'CRIMINAL', 'COMMERCIAL', 'LAND', 'TECH', 'EMPLOYMENT']
    # Use UASIN_GISHU for Eldoret
    counties = [County.NAIROBI, County.MOMBASA, County.KISUMU, County.NAKURU, County.UASIN_GISHU]

    # 1. Create Creators
    print("Creating Creators...")
    creators = []
    for i in range(5):
        fn = first_names[i]
        ln = last_names[i]
        username = f"{fn.lower()}{ln.lower()}"
        email = f"{username}@example.com"

        # Check if user exists
        if User.objects.filter(username=username).exists():
             user = User.objects.get(username=username)
        else:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=os.getenv('SEED_USER_PASSWORD'),
                first_name=fn,
                last_name=ln,
                role=User.Role.CREATOR
            )

        # Create Profile
        area = random.choice(skill_categories)
        county = random.choice(counties)

        CreatorProfile.objects.get_or_create(
            user=user,
            defaults={
                "bio": f"Experienced {area.lower().replace('_', ' ')} creator with a track record of success in {county}.",
                "skill_category": area,
                "city": county,
                "hourly_rate": random.randint(2000, 15000),
                "years_of_experience": random.randint(3, 25),
                "is_verified": True,
                "rating": round(random.uniform(3.5, 5.0), 1),
                "review_count": random.randint(0, 50),
                "phone": f"+2547{random.randint(10000000, 99999999)}"
            }
        )
        creators.append(user)
        print(f"Creator: {fn} {ln} ({area})")

    # 2. Create Clients
    print("\nCreating Clients...")
    clients = []
    for i in range(5, 8):
        fn = first_names[i]
        ln = last_names[i]
        username = f"{fn.lower()}{ln.lower()}"
        email = f"{username}@example.com"

        if User.objects.filter(username=username).exists():
             user = User.objects.get(username=username)
        else:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=os.getenv('SEED_USER_PASSWORD'),
                first_name=fn,
                last_name=ln,
                role=User.Role.CLIENT
            )
        clients.append(user)
        print(f"Client: {fn} {ln}")

    # 3. Create Sample Jobs
    print("\nCreating Sample Jobs...")
    job_titles = [
        "Need help with land transfer",
        "Brand identity refresh",
        "Company pitch deck design",
        "Product launch video edit",
        "Landing page copywriting"
    ]

    if clients:
        for title in job_titles:
            client = random.choice(clients)

            budget_val = random.randint(10000, 100000)

            Job.objects.create(
                client=client,
                title=title,
                description=f"I need a creator to help me with {title.lower()}. Please contact me if available.",
                skill_category=random.choice(skill_categories),
                job_type=Job.JobType.CONSULTING, # Default type
                county=random.choice(counties),
                budget_min=budget_val,
                budget_max=budget_val + 5000,
                status=Job.Status.OPEN,
                deadline=timezone.now() + timedelta(days=random.randint(7, 30))
            )
            print(f"Created Job: {title} by {client.username}")

    print("\nData population complete!")

if __name__ == "__main__":
    populate()
