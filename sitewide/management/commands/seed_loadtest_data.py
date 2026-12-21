from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from community.models import Question
from messaging.models import Message
from profiles.models import CreatorProfile

User = get_user_model()


class Command(BaseCommand):
    help = "Seed deterministic users, creators, posts, and messages for local load testing."

    def add_arguments(self, parser):
        parser.add_argument("--clients", type=int, default=50)
        parser.add_argument("--creators", type=int, default=20)
        parser.add_argument("--posts", type=int, default=80)
        parser.add_argument("--password", default="LoadTest123!")
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing load-test users and [LOAD] posts before reseeding.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        clients = max(options["clients"], 1)
        creators = max(options["creators"], 1)
        posts = max(options["posts"], 1)
        password = options["password"]

        if options["reset"]:
            Question.objects.filter(title__startswith="[LOAD]").delete()
            User.objects.filter(username__startswith="load_client_").delete()
            User.objects.filter(username__startswith="load_creator_").delete()

        client_users = [
            self.upsert_user(
                username=f"load_client_{index:03d}",
                email=f"load_client_{index:03d}@example.test",
                password=password,
                role=User.Role.CLIENT,
                first_name="Load",
                last_name=f"Client {index:03d}",
            )
            for index in range(1, clients + 1)
        ]

        practice_cycle = [
            CreatorProfile.Skill.UI_UX,
            CreatorProfile.Skill.AI_DATA,
            CreatorProfile.Skill.CYBERSECURITY,
            CreatorProfile.Skill.GRAPHIC_DESIGN,
            CreatorProfile.Skill.CONTENT_WRITING,
            CreatorProfile.Skill.COMMERCIAL,
            CreatorProfile.Skill.DIGITAL_MARKETING,
            CreatorProfile.Skill.VIRTUAL_ASSISTANCE,
            CreatorProfile.Skill.VIDEO_ANIMATION,
            CreatorProfile.Skill.WEB_DEV,
        ]

        creator_users = []
        for index in range(1, creators + 1):
            user = self.upsert_user(
                username=f"load_creator_{index:03d}",
                email=f"load_creator_{index:03d}@example.test",
                password=password,
                role=User.Role.CREATOR,
                first_name="Load",
                last_name=f"Creator {index:03d}",
            )
            skill_category = practice_cycle[(index - 1) % len(practice_cycle)]
            CreatorProfile.objects.update_or_create(
                user=user,
                defaults={
                    "skill_category": skill_category,
                    "city": CreatorProfile.County.NAIROBI,
                    "bio": f"Load-test creator for {skill_category.label}.",
                    "is_verified": True,
                    "rating": 4.0 + ((index % 10) / 10),
                    "review_count": index % 25,
                    "hourly_rate": 2500 + (index % 5) * 500,
                    "years_of_experience": 3 + (index % 15),
                    "projects_completed": 25 + index,
                },
            )
            creator_users.append(user)

        post_templates = [
            ("Land title dispute", "I need help with a title deed and boundary issue.", CreatorProfile.Skill.UI_UX),
            ("Conveyancing transfer", "What documents are needed for a land transfer?", CreatorProfile.Skill.CYBERSECURITY),
            ("Family custody issue", "How does custody work after separation?", CreatorProfile.Skill.GRAPHIC_DESIGN),
            ("Will and succession", "I need to write a will for my children.", CreatorProfile.Skill.CONTENT_WRITING),
            ("Employment termination", "My employer terminated me without notice.", CreatorProfile.Skill.VIRTUAL_ASSISTANCE),
            ("Tax assessment", "KRA issued an unexpected tax assessment.", CreatorProfile.Skill.DIGITAL_MARKETING),
            ("Commercial contract", "A supplier breached our contract.", CreatorProfile.Skill.COMMERCIAL),
        ]

        created_posts = []
        for index in range(1, posts + 1):
            title, content, skill_category = post_templates[(index - 1) % len(post_templates)]
            author = client_users[(index - 1) % len(client_users)]
            question, _ = Question.objects.update_or_create(
                title=f"[LOAD] {title} #{index:03d}",
                defaults={
                    "author": author,
                    "content": f"{content} Load-test post #{index:03d}.",
                    "skill_category": skill_category,
                },
            )
            created_posts.append(question)

        for index, client in enumerate(client_users[: min(len(client_users), len(creator_users))]):
            creator = creator_users[index % len(creator_users)]
            Message.objects.get_or_create(
                sender=client,
                recipient=creator,
                content=f"[LOAD] Warm-up message from {client.username}",
            )
            Message.objects.get_or_create(
                sender=creator,
                recipient=client,
                content=f"[LOAD] Warm-up reply from {creator.username}",
            )

        self.stdout.write(self.style.SUCCESS(
            f"Seeded {len(client_users)} clients, {len(creator_users)} creators, "
            f"{len(created_posts)} SkillHub posts. Password: {password}"
        ))

    def upsert_user(self, username, email, password, role, first_name, last_name):
        user, _ = User.objects.update_or_create(
            username=username,
            defaults={
                "email": email,
                "role": role,
                "first_name": first_name,
                "last_name": last_name,
                "is_email_verified": True,
                "is_active": True,
            },
        )
        user.set_password(password)
        user.save(update_fields=["password", "email", "role", "first_name", "last_name", "is_email_verified", "is_active"])
        return user
