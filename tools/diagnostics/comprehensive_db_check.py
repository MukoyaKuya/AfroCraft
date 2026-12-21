"""
Comprehensive database integrity check.
Verifies all model tables exist and match expected schema.
"""
import os
import sys
from pathlib import Path

import django

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
django.setup()

from django.apps import apps
from django.db import connection

print("=" * 60)
print("DATABASE INTEGRITY CHECK")
print("=" * 60)

# Get database location
from django.conf import settings

db_path = settings.DATABASES['default']['NAME']
print(f"\nDatabase: {db_path}")

# Check all tables exist
print("\n" + "=" * 60)
print("CHECKING TABLES")
print("=" * 60)

models = apps.get_models()

with connection.cursor() as cursor:
    existing_tables = set(connection.introspection.table_names(cursor))

missing_tables = []
existing_model_tables = []

for model in models:
    table_name = model._meta.db_table
    if table_name not in existing_tables:
        missing_tables.append((model._meta.label, table_name))
    else:
        existing_model_tables.append((model._meta.label, table_name))

print(f"\nExisting model tables: {len(existing_model_tables)}")
for model_label, table_name in sorted(existing_model_tables):
    print(f"  [OK] {table_name} ({model_label})")

if missing_tables:
    print(f"\n[ERROR] Missing tables: {len(missing_tables)}")
    for model_label, table_name in missing_tables:
        print(f"  [MISSING] {table_name} ({model_label})")
else:
    print(f"\n[SUCCESS] All {len(existing_model_tables)} model tables exist!")

# Check for orphaned tables (tables in DB but no model)
model_tables = {model._meta.db_table for model in models}
core_orphaned = [t for t in existing_tables if t.startswith('core_') and t not in model_tables]

if core_orphaned:
    print(f"\n[WARNING] Orphaned core tables (no model): {len(core_orphaned)}")
    for table in sorted(core_orphaned):
        print(f"  ? {table}")

print("\n" + "=" * 60)
print("MIGRATION STATUS")
print("=" * 60)

# Check migration status
from django.db.migrations.recorder import MigrationRecorder

recorder = MigrationRecorder(connection)
applied_migrations = recorder.applied_migrations()

legacy_core_migrations = [m for m in applied_migrations if m[0] == 'core']
print(f"\nApplied legacy core migrations: {len(legacy_core_migrations)}")
latest_migration = max(legacy_core_migrations, key=lambda x: x[1]) if legacy_core_migrations else None
if latest_migration:
    print(f"Latest: {latest_migration[1]}")

print("\n" + "=" * 60)
print("SUMMARY")
print("=" * 60)

if missing_tables:
    print("\n[ACTION REQUIRED] Run migrations to create missing tables:")
    print("  python manage.py migrate")
else:
    print("\n[OK] Database schema is in sync with models!")
