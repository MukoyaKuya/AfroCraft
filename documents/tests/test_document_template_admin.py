from decimal import Decimal
from types import SimpleNamespace

from django.contrib.admin.sites import AdminSite
from django.test import SimpleTestCase

from marketplace.admin import DocumentTemplateAdmin
from marketplace.models import DocumentTemplate


class DocumentTemplateAdminDisplayTests(SimpleTestCase):
    def setUp(self):
        self.model_admin = DocumentTemplateAdmin(DocumentTemplate, AdminSite())

    def test_reviewed_template_renders_live_badge(self):
        output = self.model_admin.approval_action(
            SimpleNamespace(is_approved=True)
        )

        self.assertIn("✓ Live", output)

    def test_free_template_renders_free_badge(self):
        output = self.model_admin.price_display(
            SimpleNamespace(price=Decimal("0.00"))
        )

        self.assertIn("FREE", output)
