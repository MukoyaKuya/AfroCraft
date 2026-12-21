"""
Management command to add featured images to articles.
Maps articles to appropriate images based on their titles and categories.
"""
from pathlib import Path

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand

from content.models import Article


class Command(BaseCommand):
    help = 'Add featured images to articles that are missing them'

    def handle(self, *args, **options):
        # Define image mapping: article_title_pattern -> image_path
        image_mapping = {
            'labour': 'static/images/images/3creators.png',  # Labour law -> creators image
            'land': 'static/images/images/ladyhomepage.jpg',  # Land law -> lady image
            'tax': 'static/images/images/ladyhomepage.jpg',  # Tax law -> lady image
            'njaga': 'static/images/images/3creators.png',  # Njaga (agency) -> creators image
        }

        articles = Article.objects.all()
        self.stdout.write(f"\nProcessing {articles.count()} articles...\n")
        
        updated = 0
        for article in articles:
            if article.image:
                self.stdout.write(self.style.SUCCESS(f"✓ {article.title} (already has image)"))
                continue
            
            # Try to find a matching image
            image_path = None
            title_lower = article.title.lower()
            
            for pattern, path in image_mapping.items():
                if pattern in title_lower:
                    image_path = path
                    break
            
            # Default to lady image if no pattern matched
            if not image_path:
                image_path = 'static/images/images/ladyhomepage.jpg'
            
            try:
                # Read image file
                full_image_path = Path(__file__).resolve().parent.parent.parent.parent / image_path
                
                if not full_image_path.exists():
                    self.stdout.write(
                        self.style.ERROR(f"✗ {article.title} - Image not found: {image_path}")
                    )
                    continue
                
                # Read and save image to article
                with open(full_image_path, 'rb') as img_file:
                    image_name = f"article_{article.id}_{Path(image_path).name}"
                    article.image.save(image_name, ContentFile(img_file.read()), save=True)
                
                self.stdout.write(
                    self.style.SUCCESS(f"✓ {article.title} - Added {Path(image_path).name}")
                )
                updated += 1
                
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f"✗ {article.title} - Error: {str(e)}")
                )
        
        self.stdout.write(f"\n{updated} articles updated successfully!\n")
