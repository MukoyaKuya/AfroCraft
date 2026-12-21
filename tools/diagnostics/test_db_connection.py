import os

import django
from dotenv import load_dotenv


def main():
    # Load environment variables
    load_dotenv()

    # Setup Django
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.dev')
    django.setup()

    from django.db import connection

    # Test database connection
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), current_user, version();")
        result = cursor.fetchone()

        db_name = result[0]
        db_user = result[1]
        db_version = result[2]

        print("=" * 60)
        print("DATABASE CONNECTION TEST")
        print("=" * 60)
        print(f"Database Name: {db_name}")
        print(f"Database User: {db_user}")
        print(f"PostgreSQL Version: {db_version}")
        print(f"Host: {connection.settings_dict['HOST']}")
        print(f"Port: {connection.settings_dict.get('PORT', 'default')}")
        print("=" * 60)
        print("Successfully connected to production database!")
        print("=" * 60)


if __name__ == "__main__":
    main()
