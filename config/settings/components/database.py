"""Database configuration component for Ujuzi.Space."""

import os

import dj_database_url

from config.settings.base import BASE_DIR, DEBUG, TESTING

DATABASES = {
    'default': dj_database_url.config(
        default=f'sqlite:///{BASE_DIR}/db.sqlite3',
        conn_max_age=int(os.getenv('CONN_MAX_AGE', 0 if DEBUG else 600)),
    )
}

# When running tests, bypass PgBouncer since test databases are created dynamically
# and PgBouncer doesn't support dynamic database names in all configurations.
if TESTING:
    _direct_url = os.getenv('DATABASE_URL_DIRECT')
    if _direct_url:
        DATABASES['default'] = dj_database_url.parse(
            _direct_url,
            conn_max_age=0,
        )

# Optional Read-Replica Configuration for read-heavy public directory queries
_replica_url = os.getenv('DATABASE_URL_REPLICA')
if _replica_url and not TESTING:
    DATABASES['replica'] = dj_database_url.parse(
        _replica_url,
        conn_max_age=int(os.getenv('CONN_MAX_AGE', 0 if DEBUG else 600)),
    )

DATABASE_ROUTERS = ['config.routers.PrimaryReplicaRouter']

