from datetime import time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from bookings.models import Appointment, AvailabilitySlot, BookingEventType
from community.models import Answer, Question
from content.models import Article
from documents.models import Document
from jobs.models import Job, JobProposal
from messaging.models import Message
from payments.models import Payment, Wallet, WalletTransaction
from profiles.models import Agency, County, CreatorProfile
from services.models import CreatorService, Service

User = get_user_model()

CANONICAL_PASSWORD = "Ujuzi123!"
ONE_PIXEL_GIF = (
    b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00"
    b"\xff\xff\xff!\xf9\x04\x01\x00\x00\x00\x00,"
    b"\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
)


class Command(BaseCommand):
    help = "Seed deterministic canonical local/dev data for release smoke testing."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete only canonical seed records before reseeding.",
        )
        parser.add_argument(
            "--password",
            default=CANONICAL_PASSWORD,
            help="Password assigned to canonical users.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Build the seed inside a transaction and roll it back.",
        )

    def handle(self, *args, **options):
        with transaction.atomic():
            if options["reset"]:
                self.delete_canonical_records()

            context = self.seed(options["password"])

            if options["dry_run"]:
                transaction.set_rollback(True)

        self.stdout.write(self.style.SUCCESS("Canonical seed completed."))
        if options["dry_run"]:
            self.stdout.write(self.style.WARNING("Dry run only; database changes were rolled back."))
        self.stdout.write(
            "Users: "
            + ", ".join(
                f"{user.username} ({user.role})"
                for user in context["users"]
            )
        )
        self.stdout.write(f"Password: {options['password']}")

    def delete_canonical_records(self):
        canonical_users = User.objects.filter(username__startswith="canonical_")
        canonical_profiles = CreatorProfile.objects.filter(user__in=canonical_users)

        WalletTransaction.objects.filter(reference__startswith="[CANON]").delete()
        Payment.objects.filter(transaction_code__startswith="CANON").delete()
        Message.objects.filter(
            sender__in=canonical_users,
            recipient__in=canonical_users,
        ).delete()
        Document.objects.filter(title__startswith="[CANON]").delete()
        JobProposal.objects.filter(job__title__startswith="[CANON]").delete()
        Job.objects.filter(title__startswith="[CANON]").delete()
        Appointment.objects.filter(client__in=canonical_users).delete()
        AvailabilitySlot.objects.filter(creator__in=canonical_profiles).delete()
        BookingEventType.objects.filter(creator__in=canonical_profiles).delete()
        Answer.objects.filter(question__title__startswith="[CANON]").delete()
        Question.objects.filter(title__startswith="[CANON]").delete()
        CreatorService.objects.filter(creator__in=canonical_profiles).delete()
        Article.objects.filter(slug__startswith="canonical-").delete()
        canonical_users.delete()
        Agency.objects.filter(name__startswith="[CANON]").delete()

    def seed(self, password):
        users = self.seed_users(password)
        agency = self.seed_agency(users["agency_admin"])
        creators = self.seed_creators(users, agency)
        services = self.seed_services()
        self.seed_creator_services(creators, services)
        self.seed_community(users, creators)
        appointments = self.seed_bookings(users, creators)
        self.seed_payments(users, creators, appointments)
        self.seed_documents(users)
        self.seed_jobs(users, creators)
        self.seed_articles()
        self.seed_messages(users, creators)

        return {
            "users": [
                users["client"],
                users["second_client"],
                users["creator"],
                users["second_creator"],
                users["agency_admin"],
            ],
        }

    def seed_users(self, password):
        specs = {
            "client": {
                "username": "canonical_client_amina",
                "email": "canonical.client.amina@example.test",
                "first_name": "Amina",
                "last_name": "Kamau",
                "role": User.Role.CLIENT,
            },
            "second_client": {
                "username": "canonical_client_otieno",
                "email": "canonical.client.otieno@example.test",
                "first_name": "Otieno",
                "last_name": "Omondi",
                "role": User.Role.CLIENT,
            },
            "creator": {
                "username": "canonical_creator_mwangi",
                "email": "canonical.creator.mwangi@example.test",
                "first_name": "Grace",
                "last_name": "Mwangi",
                "role": User.Role.CREATOR,
            },
            "second_creator": {
                "username": "canonical_creator_odhiambo",
                "email": "canonical.creator.odhiambo@example.test",
                "first_name": "Daniel",
                "last_name": "Odhiambo",
                "role": User.Role.CREATOR,
            },
            "agency_admin": {
                "username": "canonical_agency_admin",
                "email": "canonical.agency.admin@example.test",
                "first_name": "Njeri",
                "last_name": "Wambui",
                "role": User.Role.AGENCY_ADMIN,
            },
        }
        return {key: self.upsert_user(password=password, **spec) for key, spec in specs.items()}

    def upsert_user(self, username, email, first_name, last_name, role, password):
        user, _ = User.objects.update_or_create(
            username=username,
            defaults={
                "email": email,
                "first_name": first_name,
                "last_name": last_name,
                "role": role,
                "is_active": True,
                "is_email_verified": True,
                "is_identity_verified": role in {User.Role.CREATOR, User.Role.AGENCY_ADMIN},
            },
        )
        user.set_password(password)
        user.save(
            update_fields=[
                "password",
                "email",
                "first_name",
                "last_name",
                "role",
                "is_active",
                "is_email_verified",
                "is_identity_verified",
            ]
        )
        Wallet.objects.get_or_create(user=user)
        return user

    def seed_agency(self, admin):
        agency, _ = Agency.objects.update_or_create(
            name="[CANON] Mwangi Odhiambo Creators LLP",
            defaults={
                "admin": admin,
                "description": (
                    "Canonical full-service Kenyan agency used for local smoke tests."
                ),
                "website": "https://example.test/mwangi-odhiambo",
                "location": County.NAIROBI,
                "city": "Nairobi",
                "phone": "+254700000100",
                "email": "canonical.agency@example.test",
                "full_address": "8th Floor, Canonical Plaza, Nairobi",
                "skill_categories": "Web & App Development, UI/UX Design, Brand Identity, Video",
                "creator_count": 2,
                "is_verified": True,
            },
        )
        return agency

    def seed_creators(self, users, agency):
        specs = [
            (
                users["creator"],
                {
                    "skill_category": CreatorProfile.Skill.UI_UX,
                    "city": County.NAIROBI,
                    "bio": "Verified product designer focused on mobile apps and design systems.",
                    "rating": 4.8,
                    "review_count": 36,
                    "hourly_rate": 4500,
                    "years_of_experience": 11,
                    "projects_completed": 180,
                    "phone": "+254700000101",
                    "languages": "English, Kiswahili, Kikuyu",
                    "education": "University of Nairobi, BSc Computer Science",
                    "is_verified": True,
                    "is_featured": True,
                    "agency": agency,
                },
            ),
            (
                users["second_creator"],
                {
                    "skill_category": CreatorProfile.Skill.GRAPHIC_DESIGN,
                    "city": County.KISUMU,
                    "bio": "Brand identity and illustration creator for canonical testing.",
                    "rating": 4.6,
                    "review_count": 22,
                    "hourly_rate": 3500,
                    "years_of_experience": 8,
                    "projects_completed": 120,
                    "phone": "+254700000102",
                    "languages": "English, Kiswahili, Dholuo",
                    "education": "Shang Tao Media Arts College",
                    "is_verified": True,
                    "is_featured": False,
                    "agency": agency,
                },
            ),
        ]
        profiles = []
        for user, defaults in specs:
            profile, _ = CreatorProfile.objects.update_or_create(
                user=user,
                defaults=defaults,
            )
            profiles.append(profile)
        return profiles

    def seed_services(self):
        specs = [
            {
                "name": "[CANON] Mobile App UI Design",
                "slug": "canonical-mobile-app-ui",
                "skill_category": CreatorProfile.Skill.UI_UX,
                "base_price_note": "From KSh 8,000",
                "description": "Figma screens, prototype, and design system for a mobile app.",
                "icon_svg_path": "m3 11 9-7 9 7M5 10v10h14V10M8 20v-6h8v6M9 14h6",
            },
            {
                "name": "[CANON] Data Dashboard Build",
                "slug": "canonical-data-dashboard",
                "skill_category": CreatorProfile.Skill.AI_DATA,
                "base_price_note": "From KSh 5,000",
                "description": "Turn spreadsheets into an interactive analytics dashboard.",
                "icon_svg_path": "M7 3h8l4 4v14H7zM15 3v5h4M10 12h5M10 16h5M5 7H3v14h4",
            },
            {
                "name": "[CANON] Brand Identity Package",
                "slug": "canonical-brand-identity",
                "skill_category": CreatorProfile.Skill.GRAPHIC_DESIGN,
                "base_price_note": "From KSh 6,500",
                "description": "Logo, colour palette, typography, and brand guidelines.",
                "icon_svg_path": "M9 10a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm6 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM4 21a5 5 0 0 1 10 0m-4 0a5 5 0 0 1 10 0",
            },
        ]
        services = []
        for spec in specs:
            service, _ = Service.objects.update_or_create(
                slug=spec["slug"],
                defaults={
                    **spec,
                    "about_text": spec["description"],
                    "common_types": ["Discovery call", "Fixed-scope project", "Monthly retainer"],
                },
            )
            services.append(service)
        return services

    def seed_creator_services(self, creators, services):
        prices = [Decimal("8500.00"), Decimal("5000.00"), Decimal("6500.00")]
        for index, service in enumerate(services):
            creator = creators[index % len(creators)]
            CreatorService.objects.update_or_create(
                creator=creator,
                service=service,
                defaults={
                    "price": prices[index],
                    "custom_description": f"Canonical offering for {service.name}.",
                    "is_active": True,
                },
            )

    def seed_community(self, users, creators):
        question, _ = Question.objects.update_or_create(
            title="[CANON] How detailed should a website brief be?",
            defaults={
                "author": users["client"],
                "content": (
                    "I am hiring a developer for a small business website. What should the brief "
                    "include before I post the job?"
                ),
                "skill_category": CreatorProfile.Skill.UI_UX,
                "views": 42,
            },
        )
        Answer.objects.update_or_create(
            question=question,
            author=creators[0].user,
            defaults={
                "content": (
                    "List pages, features, examples you like, content owner, budget range, and deadline; "
                    "agree milestones before releasing escrow funds."
                ),
                "is_accepted": True,
            },
        )
        return question

    def seed_bookings(self, users, creators):
        appointment_date = timezone.localdate() + timedelta(days=7)
        slot, _ = AvailabilitySlot.objects.update_or_create(
            creator=creators[0],
            date=appointment_date,
            start_time=time(10, 0),
            defaults={"end_time": time(10, 30), "is_booked": True},
        )
        appointment, _ = Appointment.objects.update_or_create(
            client=users["client"],
            creator=creators[0],
            date=appointment_date,
            time=time(10, 0),
            defaults={
                "message": "[CANON] Need a brand identity for a new product launch.",
                "status": Appointment.Status.CONFIRMED,
                "meeting_link": "https://meet.example.test/canonical-discovery-call",
                "slot": slot,
            },
        )
        BookingEventType.objects.update_or_create(
            creator=creators[0],
            slug="canonical-consultation",
            defaults={
                "name": "[CANON] 30 minute discovery call",
                "description": "Canonical booking type for local smoke testing.",
                "duration_minutes": 30,
                "price": Decimal("4500.00"),
                "location_type": BookingEventType.LocationType.VIDEO,
                "location_label": "Video Meeting",
                "is_active": True,
            },
        )
        return [appointment]

    def seed_payments(self, users, creators, appointments):
        Payment.objects.update_or_create(
            transaction_code="CANONPAY001",
            defaults={
                "appointment": appointments[0],
                "amount": Decimal("4500.00"),
                "phone_number": "254700000001",
                "status": Payment.Status.COMPLETED,
                "receipt_number": "CANONRCPT001",
            },
        )
        wallet, _ = Wallet.objects.get_or_create(user=creators[0].user)
        wallet.balance = Decimal("4500.00")
        wallet.save(update_fields=["balance"])
        WalletTransaction.objects.update_or_create(
            wallet=wallet,
            reference="[CANON] Completed consultation payment CANONPAY001",
            defaults={
                "amount": Decimal("4500.00"),
                "transaction_type": WalletTransaction.TransactionType.EARNING,
            },
        )
        Wallet.objects.get_or_create(user=users["client"])

    def seed_documents(self, users):
        path = "secure_vault/canonical/sample-project-brief.txt"
        self.ensure_storage_file(
            path,
            b"Canonical sample project brief for local document smoke testing.\n",
        )
        Document.objects.update_or_create(
            user=users["client"],
            title="[CANON] Project Brief Notes",
            defaults={
                "file": path,
                "category": Document.Category.CONTRACT,
                "description": "Canonical document record for vault smoke testing.",
                "is_shared": True,
                "ai_summary": "Sample project brief covering scope, deliverables, and timeline.",
                "ai_metadata": {"parties": ["Client", "Creator"], "currency": "KES"},
                "is_ai_processed": True,
            },
        )

    def seed_jobs(self, users, creators):
        job, _ = Job.objects.update_or_create(
            title="[CANON] Design and build a product landing page",
            defaults={
                "client": users["second_client"],
                "description": "Need a landing page designed and built with a contact form and M-Pesa checkout.",
                "job_type": Job.JobType.CONTENT_WRITING,
                "skill_category": CreatorProfile.Skill.AI_DATA,
                "county": County.NAIROBI,
                "budget_type": Job.BudgetType.FIXED,
                "budget_min": Decimal("12000.00"),
                "budget_max": Decimal("18000.00"),
                "deadline": timezone.localdate() + timedelta(days=14),
                "urgency": False,
                "status": Job.Status.OPEN,
            },
        )
        JobProposal.objects.update_or_create(
            job=job,
            professional=creators[0].user,
            defaults={
                "cover_letter": "I can design and build the landing page within 3 days.",
                "proposed_rate": Decimal("15000.00"),
                "rate_type": Job.BudgetType.FIXED,
                "estimated_duration": "3 days",
                "status": JobProposal.Status.SHORTLISTED,
            },
        )

    def seed_articles(self):
        articles = [
            {
                "title": "[CANON] How to Write a Great Creative Brief",
                "slug": "canonical-creative-brief-guide",
                "category": Article.Category.GUIDE,
                "image": "articles/canonical-creative-brief.gif",
                "meta_description": "A canonical checklist for writing a clear creative brief.",
            },
            {
                "title": "[CANON] Pricing Your Freelance Design Work",
                "slug": "canonical-freelance-pricing",
                "category": Article.Category.INSIGHTS,
                "image": "articles/canonical-freelance-pricing.gif",
                "meta_description": "Canonical pricing guide for freelance smoke tests.",
            },
        ]
        for spec in articles:
            self.ensure_storage_file(spec["image"], ONE_PIXEL_GIF)
            Article.objects.update_or_create(
                slug=spec["slug"],
                defaults={
                    "title": spec["title"],
                    "content": (
                        "<p>This canonical article exists to verify articles, media, "
                        "categories, slugs, and public rendering in local environments.</p>"
                    ),
                    "image": spec["image"],
                    "author_name": "Ujuzi.Space Editorial Team",
                    "author_title": "Creator Success Desk",
                    "author_affiliation": "Ujuzi.Space",
                    "category": spec["category"],
                    "meta_description": spec["meta_description"],
                    "is_published": True,
                },
            )

    def seed_messages(self, users, creators):
        Message.objects.get_or_create(
            sender=users["client"],
            recipient=creators[0].user,
            content="[CANON] Hello, I need help designing a landing page.",
        )
        Message.objects.get_or_create(
            sender=creators[0].user,
            recipient=users["client"],
            content="[CANON] Please share your brand assets and example sites you like.",
        )

    def ensure_storage_file(self, path, content):
        if not default_storage.exists(path):
            default_storage.save(path, ContentFile(content))
