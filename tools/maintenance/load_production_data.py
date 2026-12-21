"""
Script to load development data into production database
Run this with: DATABASE_URL=<production_url> python load_production_data.py
"""

import os

import django

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

from django.core.management import call_command

print("=" * 60)
print("Loading Production Data")
print("=" * 60)

# this will help Load the data
data_files = [
    'data_export.json',
    'content_export.json',
]

for data_file in data_files:
    if os.path.exists(data_file):
        print(f"\nLoading {data_file}...")
        try:
            call_command('loaddata', data_file)
            print(f"✅ Successfully loaded {data_file}")
        except Exception as e:
            print(f"❌ Error loading {data_file}: {e}")
    else:
        print(f"⚠️  {data_file} not found, skipping...")

print("\n" + "=" * 60)
print("Data loading complete!")
print("=" * 60)
