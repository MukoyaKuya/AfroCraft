from types import SimpleNamespace
from unittest.mock import patch

from django.contrib import admin
from django.contrib.admin.sites import AdminSite
from django.test import SimpleTestCase

from profiles.admin import AgencyAdmin
from profiles.models import Agency, CreatorProfile


class AgencyAdminSaveRelatedTests(SimpleTestCase):
    def setUp(self):
        self.model_admin = AgencyAdmin(Agency, AdminSite())

    @patch.object(Agency.objects, "filter")
    @patch.object(CreatorProfile.objects, "filter")
    @patch.object(admin.ModelAdmin, "save_related")
    def test_changelist_save_preserves_professional_assignments(
        self,
        save_related,
        profile_filter,
        agency_filter,
    ):
        form = SimpleNamespace(
            cleaned_data={"is_verified": True},
            instance=SimpleNamespace(pk=1),
        )

        self.model_admin.save_related(
            request=SimpleNamespace(),
            form=form,
            formsets=[],
            change=True,
        )

        save_related.assert_called_once()
        profile_filter.assert_not_called()
        agency_filter.assert_not_called()
