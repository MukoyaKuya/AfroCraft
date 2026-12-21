"""
Database routing configuration for Ujuzi.Space.
Directs read-heavy analytical queries and public directory reads to a read-replica when configured.
"""

from django.conf import settings


class PrimaryReplicaRouter:
    """
    Router to send read-heavy operations to replica database when available.
    Writes and transactional operations always go to default (primary).
    """
    READ_REPLICA_APPS = {'profiles', 'services', 'content'}

    def db_for_read(self, model, **hints):
        """
        Reads go to replica for read-heavy apps if a replica database is configured.
        """
        if 'replica' in getattr(settings, 'DATABASES', {}) and model._meta.app_label in self.READ_REPLICA_APPS:
            return 'replica'
        return 'default'

    def db_for_write(self, model, **hints):
        """
        All writes go to default primary database.
        """
        return 'default'

    def allow_relation(self, obj1, obj2, **hints):
        """
        Allow relations if both objects are in the primary/replica pool.
        """
        db_list = ('default', 'replica')
        if obj1._state.db in db_list and obj2._state.db in db_list:
            return True
        return None

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        """
        All migrations run on primary default database only.
        """
        return db != 'replica'
