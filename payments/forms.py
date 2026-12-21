import re
from decimal import Decimal

from django import forms
from django.utils import timezone


class MilestoneCreateForm(forms.Form):
    title = forms.CharField(max_length=255, strip=True)
    description = forms.CharField(required=False, widget=forms.Textarea, strip=True)
    amount = forms.DecimalField(min_value=Decimal("10.00"), max_digits=10, decimal_places=2)
    due_date = forms.DateField(required=False, input_formats=["%Y-%m-%d"])

    def clean_due_date(self):
        due_date = self.cleaned_data.get("due_date")
        if due_date and due_date < timezone.localdate():
            raise forms.ValidationError("Due date cannot be in the past.")
        return due_date


class MilestoneFundForm(forms.Form):
    phone_number = forms.CharField(required=False, max_length=20)

    def __init__(self, *args, fallback_phone=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fallback_phone = fallback_phone or ""

    def clean_phone_number(self):
        raw_phone = (self.cleaned_data.get("phone_number") or self.fallback_phone or "").strip()
        if raw_phone.startswith("+"):
            raw_phone = raw_phone[1:]
        raw_phone = re.sub(r"[\s\-()]", "", raw_phone)
        if raw_phone.startswith("0"):
            raw_phone = "254" + raw_phone[1:]

        if not re.fullmatch(r"2547\d{8}", raw_phone):
            raise forms.ValidationError("Enter an M-Pesa number in the format 2547XXXXXXXX.")
        return raw_phone


class MilestoneActionForm(forms.Form):
    confirm = forms.BooleanField(required=False)
