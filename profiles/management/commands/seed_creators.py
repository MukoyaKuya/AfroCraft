from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from profiles.models import ClientRecommendation, County, CreatorProfile
from profiles.services import invalidate_creator_directory_cache

User = get_user_model()


class Command(BaseCommand):
    help = "Seeds the database with 3 vetted digital creators"

    def handle(self, *args, **options):
        self.stdout.write("Seeding 3 digital creators...")

        with transaction.atomic():
            # 1. Ensure a verified client user exists to author recommendations
            client_user, _ = User.objects.get_or_create(
                username="client_david",
                defaults={
                    "first_name": "David",
                    "last_name": "Kariuki",
                    "email": "david.kariuki@example.com",
                    "role": User.Role.CLIENT,
                    "is_active": True,
                    "is_email_verified": True,
                },
            )
            if not client_user.has_usable_password():
                client_user.set_password("AfroCraft2026!")
                client_user.save()

            client_sarah, _ = User.objects.get_or_create(
                username="client_sarah",
                defaults={
                    "first_name": "Sarah",
                    "last_name": "Ndegwa",
                    "email": "sarah.ndegwa@example.com",
                    "role": User.Role.CLIENT,
                    "is_active": True,
                    "is_email_verified": True,
                },
            )
            if not client_sarah.has_usable_password():
                client_sarah.set_password("AfroCraft2026!")
                client_sarah.save()

            # 2. Creators definitions
            creators_data = [
                {
                    "username": "amina_dev",
                    "first_name": "Amina",
                    "last_name": "Omondi",
                    "email": "amina.omondi@afrocraft.io",
                    "skill_category": CreatorProfile.Skill.WEB_DEV,
                    "city": County.NAIROBI,
                    "bio": (
                        "Senior Full-Stack Software Engineer with 6+ years of experience building "
                        "scalable web applications, fintech platforms, and robust REST APIs. "
                        "Specialized in Python/Django backends, React/Next.js frontends, and cloud microservices."
                    ),
                    "skills_list": "Python, Django, React, Next.js, PostgreSQL, Docker, Redis, REST APIs, TailwindCSS",
                    "hourly_rate": 4500,
                    "years_of_experience": 6,
                    "projects_completed": 34,
                    "rating": 4.95,
                    "review_count": 18,
                    "github_url": "https://github.com/amina-omondi",
                    "portfolio_url": "https://aminaomondi.dev",
                    "linkedin_url": "https://linkedin.com/in/amina-omondi",
                    "phone": "+254712345671",
                    "education": "B.Sc. Computer Science, University of Nairobi",
                    "recommendations": [
                        (
                            client_user,
                            5,
                            "Amina architected our fintech payments API flawlessly. Exceptional communication and delivered 2 weeks ahead of schedule!",
                        ),
                        (
                            client_sarah,
                            5,
                            "One of the best Django & React developers in Nairobi. High-grade code quality, comprehensive unit tests, and solid documentation.",
                        ),
                    ],
                },
                {
                    "username": "kofi_ux",
                    "first_name": "Kofi",
                    "last_name": "Mensah",
                    "email": "kofi.mensah@afrocraft.io",
                    "skill_category": CreatorProfile.Skill.UI_UX,
                    "city": County.MOMBASA,
                    "bio": (
                        "Lead Product & UI/UX Designer passionate about crafting intuitive, high-converting "
                        "digital products for African startups. Expert in end-to-end design systems, "
                        "mobile-first interfaces, user journey mapping, and interactive Figma prototypes."
                    ),
                    "skills_list": "Figma, Design Systems, Mobile App UI, Prototyping, Wireframing, User Research, Webflow",
                    "hourly_rate": 3800,
                    "years_of_experience": 5,
                    "projects_completed": 28,
                    "rating": 4.90,
                    "review_count": 14,
                    "github_url": "https://github.com/kofi-mensah",
                    "portfolio_url": "https://dribbble.com/kofi-mensah",
                    "linkedin_url": "https://linkedin.com/in/kofi-mensah-design",
                    "phone": "+254712345672",
                    "education": "B.A. Digital Arts & Design, Technical University of Mombasa",
                    "recommendations": [
                        (
                            client_user,
                            5,
                            "Kofi completely redesigned our SaaS dashboard. User engagement surged 45% immediately after release. Highly recommended!",
                        ),
                        (
                            client_sarah,
                            5,
                            "Tremendous eye for typography, micro-interactions, and design systems. Transformed our rough sketches into a stunning Figma kit.",
                        ),
                    ],
                },
                {
                    "username": "zuri_ai",
                    "first_name": "Zuri",
                    "last_name": "Kimani",
                    "email": "zuri.kimani@afrocraft.io",
                    "skill_category": CreatorProfile.Skill.AI_DATA,
                    "city": County.NAIROBI,
                    "bio": (
                        "Applied AI Engineer & Data Scientist helping startups and enterprises leverage "
                        "Large Language Models (LLMs), autonomous AI agents, automated workflow pipelines, "
                        "and predictive business analytics to scale operations."
                    ),
                    "skills_list": "Python, PyTorch, OpenAI API, LangChain, AI Agents, Data Pipelines, FastAPI, Pandas, Scikit-Learn",
                    "hourly_rate": 5500,
                    "years_of_experience": 4,
                    "projects_completed": 21,
                    "rating": 5.00,
                    "review_count": 12,
                    "github_url": "https://github.com/zuri-kimani",
                    "portfolio_url": "https://zurikimani.ai",
                    "linkedin_url": "https://linkedin.com/in/zuri-kimani-ai",
                    "phone": "+254712345673",
                    "education": "M.Sc. Artificial Intelligence, Strathmore University",
                    "recommendations": [
                        (
                            client_user,
                            5,
                            "Zuri built a custom RAG AI support agent for our platform. Handled thousands of customer queries with pinpoint accuracy!",
                        ),
                    ],
                },
            ]

            created_count = 0
            for item in creators_data:
                user, _ = User.objects.get_or_create(
                    username=item["username"],
                    defaults={
                        "first_name": item["first_name"],
                        "last_name": item["last_name"],
                        "email": item["email"],
                        "role": User.Role.CREATOR,
                        "is_active": True,
                        "is_email_verified": True,
                    },
                )
                user.first_name = item["first_name"]
                user.last_name = item["last_name"]
                user.email = item["email"]
                user.role = User.Role.CREATOR
                user.is_active = True
                user.is_email_verified = True
                if not user.has_usable_password():
                    user.set_password("AfroCraft2026!")
                user.save()

                profile, _ = CreatorProfile.objects.get_or_create(
                    user=user,
                    defaults={
                        "skill_category": item["skill_category"],
                        "city": item["city"],
                        "bio": item["bio"],
                        "skills_list": item["skills_list"],
                        "hourly_rate": item["hourly_rate"],
                        "years_of_experience": item["years_of_experience"],
                        "projects_completed": item["projects_completed"],
                        "rating": item["rating"],
                        "review_count": item["review_count"],
                        "is_verified": True,
                        "background_check_status": CreatorProfile.BackgroundCheckStatus.VERIFIED,
                        "github_url": item["github_url"],
                        "portfolio_url": item["portfolio_url"],
                        "linkedin_url": item["linkedin_url"],
                        "phone": item["phone"],
                        "education": item["education"],
                        "languages": "English, Swahili",
                    },
                )
                profile.skill_category = item["skill_category"]
                profile.city = item["city"]
                profile.bio = item["bio"]
                profile.skills_list = item["skills_list"]
                profile.hourly_rate = item["hourly_rate"]
                profile.years_of_experience = item["years_of_experience"]
                profile.projects_completed = item["projects_completed"]
                profile.rating = item["rating"]
                profile.review_count = item["review_count"]
                profile.is_verified = True
                profile.background_check_status = CreatorProfile.BackgroundCheckStatus.VERIFIED
                profile.github_url = item["github_url"]
                profile.portfolio_url = item["portfolio_url"]
                profile.linkedin_url = item["linkedin_url"]
                profile.phone = item["phone"]
                profile.education = item["education"]
                profile.save()

                for client, rating, comment in item["recommendations"]:
                    ClientRecommendation.objects.update_or_create(
                        creator=profile,
                        client=client,
                        defaults={
                            "rating": rating,
                            "comment": comment,
                        },
                    )

                created_count += 1
                self.stdout.write(
                    self.style.SUCCESS(
                        f"  -> Seeded creator: {user.get_full_name()} (@{user.username}) "
                        f"[{profile.get_skill_category_display()}, {profile.city}]"
                    )
                )

            # Invalidate directory cache so new creators appear immediately
            invalidate_creator_directory_cache()

        self.stdout.write(self.style.SUCCESS(f"Successfully seeded {created_count} creators."))
