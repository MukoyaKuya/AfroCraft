"""
Identity and credential background-check helpers.

Background checks are performed manually by platform administrators through
the admin portal verification queue (see admin_portal.views). This module
only runs automated pre-checks (document presence) and queues profiles for
manual review — it never auto-verifies anyone.
"""
import logging

from profiles.models import CreatorProfile

logger = logging.getLogger(__name__)

# Creators are verified by manual ID + portfolio review. Qualification
# certificates are optional, so no document is mandatory for the pre-check.
REQUIRED_DOCUMENT_FIELDS: tuple[str, ...] = ()


def perform_background_check(profile_id):
    """Run automated pre-checks and queue the profile for manual verification.

    Returns a dict with ``status`` and ``reason``:

    - ``FAILED``: required documents are missing; the user must re-submit.
    - ``IN_PROGRESS``: pre-checks passed; queued for manual admin review.
    - ``ERROR``: profile not found.
    """
    try:
        profile = CreatorProfile.objects.get(pk=profile_id)
    except CreatorProfile.DoesNotExist:
        return {'status': 'ERROR', 'reason': 'Profile not found'}

    if not all(getattr(profile, field) for field in REQUIRED_DOCUMENT_FIELDS):
        profile.background_check_status = CreatorProfile.BackgroundCheckStatus.FAILED
        profile.background_check_notes = 'Missing required documents for verification.'
        profile.save(update_fields=['background_check_status', 'background_check_notes'])
        return {
            'status': 'FAILED',
            'reason': 'Missing required documents for verification'
        }

    profile.background_check_status = CreatorProfile.BackgroundCheckStatus.IN_PROGRESS
    profile.save(update_fields=['background_check_status'])
    logger.info("Profile %s queued for manual background verification", profile_id)
    return {
        'status': 'IN_PROGRESS',
        'reason': 'Documents received. Queued for manual verification by platform administrators.'
    }
