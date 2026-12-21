from django import forms

from bookings.models import Appointment


class AppointmentForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ["date", "time", "message"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date", "class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"}),
            "time": forms.TimeInput(attrs={"type": "time", "class": "w-full px-4 py-3 border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all"}),
            "message": forms.Textarea(attrs={"rows": 4, "class": "w-full px-4 py-3 border border-gray-200 rounded-xl focus:ring-2 focus:ring-[#0A66C2] focus:border-transparent outline-none transition-all", "placeholder": "Briefly describe your legal matter..."}),
        }
