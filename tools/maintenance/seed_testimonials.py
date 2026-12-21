import os
import sys
from pathlib import Path

import django

# Setup Django environment
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

from profiles.models import Testimonial


def run():
    testimonials_data = [
        {
            'client_name': 'Jane Mwangi',
            'client_location': 'Nairobi',
            'rating': 5,
            'service_type': 'Land Dispute',
            'testimonial_text': 'Ujuzi.Space connected me with an excellent creator who helped resolve my land dispute. The process was transparent and affordable.',
            'is_approved': True,
            'is_featured': True,
            'display_order': 1,
        },
        {
            'client_name': 'David Ochieng',
            'client_location': 'Kisumu',
            'rating': 5,
            'service_type': 'Brand Identity',
            'testimonial_text': 'I needed a full brand identity in two weeks. The designer I found through Ujuzi.Space was fast, professional and easy to work with.',
            'is_approved': True,
            'is_featured': True,
            'display_order': 2,
        },
        {
            'client_name': 'Sarah Wanjiku',
            'client_location': 'Mombasa',
            'rating': 4,
            'service_type': 'E-Commerce Store',
            'testimonial_text': 'Launching my online store was a breeze thanks to the Shopify developer I hired here. Saved me weeks of trial and error.',
            'is_approved': True,
            'is_featured': True,
            'display_order': 3,
        },
        {
            'client_name': 'Kipchoge K.',
            'client_location': 'Eldoret',
            'rating': 5,
            'service_type': 'Employment Law',
            'testimonial_text': 'When I was unfairly dismissed, I did not know where to turn. Ujuzi.Space helped me find an employment expert who won my case.',
            'is_approved': True,
            'is_featured': True,
            'display_order': 4,
        },
    ]

    print("Seeding testimonials...")
    for data in testimonials_data:
        Testimonial.objects.get_or_create(
            client_name=data['client_name'],
            defaults=data
        )
    print("Done seeding testimonials.")

if __name__ == '__main__':
    run()
