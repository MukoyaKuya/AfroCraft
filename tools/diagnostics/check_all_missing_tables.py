"""
Check which model tables are defined but missing from the database.
"""
import os
import sys
from pathlib import Path

import django

# Setup Django
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

from django.apps import apps
from django.db import connection

print("Checking for missing tables...\n")

models = apps.get_models()

# Get all existing tables
with connection.cursor() as cursor:
    existing_tables = set(connection.introspection.table_names(cursor))

print(f"Total existing tables in database: {len(existing_tables)}\n")

# Check which model tables are missing
missing_tables = []
for model in models:
    table_name = model._meta.db_table
    if table_name not in existing_tables:
        missing_tables.append((model._meta.label, table_name))

if missing_tables:
    print(f"[ERROR] Found {len(missing_tables)} missing tables:")
    for model_label, table_name in missing_tables:
        print(f"  - {table_name} (model: {model_label})")
else:
    print("[SUCCESS] All model tables exist in the database!")
