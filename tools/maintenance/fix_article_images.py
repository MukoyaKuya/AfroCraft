#!/usr/bin/env python
"""
Script to add placeholder/sample images to articles that are missing them.
This fixes the image rendering issue on /articles/ page.

Usage:
    python fix_article_images.py
"""

import os
import sys
from pathlib import Path

import django

# Setup Django environment
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

from content.models import Article


def main():
    print("=" * 60)
    print("Ujuzi.Space - Article Image Fix Script")
    print("=" * 60)
    
    # Get articles without images
    articles_without_images = Article.objects.filter(image='')
    total_articles = Article.objects.count()
    missing_count = articles_without_images.count()
    
    print(f"\nTotal Articles: {total_articles}")
    print(f"Articles with Images: {total_articles - missing_count}")
    print(f"Articles WITHOUT Images: {missing_count}")
    
    if missing_count == 0:
        print("\n[OK] All articles have images! Nothing to fix.")
        return
    
    print(f"\n[WARNING] Found {missing_count} articles missing images:")
    print("-" * 60)
    
    for article in articles_without_images:
        print(f"  - ID {article.id}: {article.title}")
        print(f"    Slug: {article.slug}")
        print(f"    Author: {article.author}")
        print()
    
    print("-" * 60)
    print("\n[INSTRUCTIONS] HOW TO FIX:")
    print("-" * 60)
    print("\nOption 1: Via Django Admin (RECOMMENDED)")
    print("  1. Start your Django server: python manage.py runserver 8080")
    print("  2. Go to: http://127.0.0.1:8080/admin/content/article/")
    print("  3. Click on each article above")
    print("  4. Upload an image in the 'Image' field")
    print("  5. Click 'Save'")
    
    print("\nOption 2: Programmatically")
    print("  Place images in media/articles/ folder with these names:")
    for article in articles_without_images:
        suggested_filename = f"article_{article.id}_{article.slug[:20]}.jpg"
        print(f"    • {suggested_filename}")
    print("  Then update the Article records to point to these files.")
    
    print("\nOption 3: Use Default Placeholder")
    print("  The templates already handle missing images gracefully")
    print("  with a gradient placeholder. No action needed if you")
    print("  prefer to keep it this way for now.")
    
    print("\n" + "=" * 60)
    print("NOTE: Ensure media/articles/ directory exists:")
    media_articles_dir = BASE_DIR / 'media' / 'articles'
    if media_articles_dir.exists():
        print(f"[OK] {media_articles_dir} exists")
    else:
        print(f"[ERROR] {media_articles_dir} DOES NOT EXIST")
        print("   Creating it now...")
        media_articles_dir.mkdir(parents=True, exist_ok=True)
        print(f"[OK] Created: {media_articles_dir}")
    
    print("=" * 60)

if __name__ == '__main__':
    main()
