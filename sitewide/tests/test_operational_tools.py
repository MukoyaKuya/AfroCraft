import os
from unittest.mock import patch

from django.test import SimpleTestCase

from tools.verify_media_backup_readiness import verify


class OperationalToolTests(SimpleTestCase):
    def test_media_backup_readiness_passes_with_release_evidence(self):
        evidence = {
            "GS_BUCKET_NAME": "ujuzi-prod-media",
            "GS_PUBLIC_MEDIA": "False",
            "MEDIA_BACKUP_URI": "gs://ujuzi-prod-media-backups/releases/2026-07-05",
            "MEDIA_BACKUP_SNAPSHOT_AT": "2026-07-05T00:00:00Z",
            "MEDIA_RESTORE_DRILL_AT": "2026-07-05T01:00:00Z",
        }

        with patch.dict(os.environ, evidence, clear=False):
            passed, failures = verify()

        self.assertTrue(passed)
        self.assertEqual(failures, [])

    def test_media_backup_readiness_fails_without_restore_drill(self):
        evidence = {
            "GS_BUCKET_NAME": "ujuzi-prod-media",
            "GS_PUBLIC_MEDIA": "False",
            "MEDIA_BACKUP_URI": "gs://ujuzi-prod-media-backups/releases/2026-07-05",
            "MEDIA_BACKUP_SNAPSHOT_AT": "2026-07-05T00:00:00Z",
            "MEDIA_RESTORE_DRILL_AT": "",
        }

        with patch.dict(os.environ, evidence, clear=False):
            passed, failures = verify()

        self.assertFalse(passed)
        self.assertTrue(any("MEDIA_RESTORE_DRILL_AT" in failure for failure in failures))
